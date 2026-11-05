import { serve } from "https://deno.land/std@0.224.0/http/server.ts";
import { createClient } from "npm:@supabase/supabase-js@2";

const runtime = globalThis as typeof globalThis & {
  Deno?: { env: { get(name: string): string | undefined } };
};
const getEnv = (name: string) => runtime.Deno?.env.get(name);

const corsHeaders = {
  "Access-Control-Allow-Origin": getEnv("APP_ORIGIN") ?? "*",
  "Access-Control-Allow-Headers":
    "authorization, x-client-info, apikey, content-type",
  "Access-Control-Allow-Methods": "POST, OPTIONS",
};

function jsonResponse(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { ...corsHeaders, "Content-Type": "application/json" },
  });
}

function toHex(bytes: Uint8Array): string {
  return Array.from(bytes)
    .map((b) => b.toString(16).padStart(2, "0"))
    .join("");
}

function constantTimeEqual(a: string, b: string): boolean {
  if (a.length !== b.length) return false;

  let difference = 0;
  for (let i = 0; i < a.length; i++) {
    difference |= a.charCodeAt(i) ^ b.charCodeAt(i);
  }
  return difference === 0;
}

async function makeSignature(
  orderId: string,
  paymentId: string,
  secret: string,
): Promise<string> {
  const key = await crypto.subtle.importKey(
    "raw",
    new TextEncoder().encode(secret),
    { name: "HMAC", hash: "SHA-256" },
    false,
    ["sign"],
  );

  const signature = await crypto.subtle.sign(
    "HMAC",
    key,
    new TextEncoder().encode(orderId + "|" + paymentId),
  );

  return toHex(new Uint8Array(signature));
}

serve(async (req) => {
  if (req.method === "OPTIONS") {
    return new Response("ok", { headers: corsHeaders });
  }

  if (req.method !== "POST") {
    return jsonResponse({ error: "Method not allowed" }, 405);
  }

  try {
    const authorization = req.headers.get("Authorization");

    if (!authorization?.startsWith("Bearer ")) {
      return jsonResponse({ error: "Authentication required" }, 401);
    }

    const supabaseUrl = getEnv("SUPABASE_URL");
    const anonKey = getEnv("SUPABASE_ANON_KEY");
    const serviceRoleKey = getEnv("SUPABASE_SERVICE_ROLE_KEY");
    const keyId = getEnv("RAZORPAY_KEY_ID");
    const keySecret = getEnv("RAZORPAY_KEY_SECRET");

    if (!supabaseUrl || !anonKey || !serviceRoleKey || !keyId || !keySecret) {
      return jsonResponse(
        { error: "Payment service configuration is incomplete" },
        500,
      );
    }

    // Authenticate the current user.
    const userClient = createClient(supabaseUrl, anonKey, {
      global: { headers: { Authorization: authorization } },
      auth: { persistSession: false, autoRefreshToken: false },
    });

    const {
      data: { user },
      error: authError,
    } = await userClient.auth.getUser();

    if (authError || !user) {
      return jsonResponse({ error: "Invalid session" }, 401);
    }

    const body = await req.json();

    const orderId = body?.razorpay_order_id;
    const paymentId = body?.razorpay_payment_id;
    const submittedSignature = body?.razorpay_signature;

    if (
      typeof orderId !== "string" ||
      typeof paymentId !== "string" ||
      typeof submittedSignature !== "string" ||
      !orderId ||
      !paymentId ||
      !submittedSignature
    ) {
      return jsonResponse(
        {
          error:
            "razorpay_order_id, razorpay_payment_id, and razorpay_signature are required",
        },
        400,
      );
    }

    const admin = createClient(supabaseUrl, serviceRoleKey, {
      auth: { persistSession: false, autoRefreshToken: false },
    });

    /*
     * Assumption: profiles.id equals auth.users.id.
     * Verify this relationship before deployment.
     */
    const { data: profile, error: profileError } = await admin
      .from("profiles")
      .select("id")
      .eq("id", user.id)
      .maybeSingle();

    if (profileError) {
      console.error("Profile query failed:", profileError.message);
      return jsonResponse({ error: "Unable to verify profile" }, 500);
    }

    if (!profile) {
      return jsonResponse({ error: "Rider profile not found" }, 403);
    }

    const { data: payment, error: paymentError } = await admin
      .from("payments")
      .select(
        "id,ride_id,rider_id,amount,currency,status,provider,provider_order_id,provider_payment_id",
      )
      .eq("provider_order_id", orderId)
      .eq("rider_id", profile.id)
      .eq("provider", "razorpay")
      .maybeSingle();

    if (paymentError) {
      console.error("Payment lookup failed:", paymentError.message);
      return jsonResponse({ error: "Unable to retrieve payment" }, 500);
    }

    if (!payment) {
      return jsonResponse(
        { error: "Payment order not found for this rider" },
        404,
      );
    }

    if (payment.status === "completed") {
      if (payment.provider_payment_id === paymentId) {
        return jsonResponse({
          success: true,
          status: "completed",
          message: "Payment has already been verified",
        });
      }

      return jsonResponse(
        { error: "Order was already completed with another payment ID" },
        409,
      );
    }

    // Verify Razorpay's checkout signature.
    const expectedSignature = await makeSignature(
      orderId,
      paymentId,
      keySecret,
    );

    if (!constantTimeEqual(expectedSignature, submittedSignature)) {
      return jsonResponse({ error: "Invalid payment signature" }, 400);
    }

    // Ask Razorpay for the authoritative payment status.
    const razorpayResponse = await fetch(
      `https://api.razorpay.com/v1/payments/${encodeURIComponent(paymentId)}`,
      {
        headers: {
          Authorization: `Basic ${btoa(`${keyId}:${keySecret}`)}`,
        },
      },
    );

    const razorpayPayment = await razorpayResponse.json();

    if (!razorpayResponse.ok) {
      console.error("Razorpay lookup failed:", razorpayResponse.status);
      return jsonResponse(
        { error: "Unable to confirm payment with Razorpay" },
        502,
      );
    }

    if (razorpayPayment.order_id !== orderId) {
      return jsonResponse(
        { error: "Payment does not match the expected order" },
        400,
      );
    }

    const expectedPaise = Math.round(Number(payment.amount) * 100);

    if (
      !Number.isSafeInteger(expectedPaise) ||
      expectedPaise <= 0 ||
      razorpayPayment.amount !== expectedPaise ||
      razorpayPayment.currency !== payment.currency
    ) {
      return jsonResponse(
        { error: "Payment amount or currency does not match" },
        400,
      );
    }

    let newStatus: "pending" | "processing" | "completed" | "failed";

    if (razorpayPayment.status === "captured") {
      newStatus = "completed";
    } else if (razorpayPayment.status === "authorized") {
      newStatus = "processing";
    } else if (razorpayPayment.status === "failed") {
      newStatus = "failed";
    } else {
      newStatus = "pending";
    }

    const { data: updatedPayment, error: updateError } = await admin
      .from("payments")
      .update({
        status: newStatus,
        provider_payment_id: paymentId,
        provider_signature: submittedSignature,
        updated_at: new Date().toISOString(),
      })
      .eq("id", payment.id)
      .eq("rider_id", profile.id)
      .eq("provider_order_id", orderId)
      .select("id,status")
      .single();

    if (updateError || !updatedPayment) {
      console.error("Payment update failed:", updateError?.message);
      return jsonResponse({ error: "Unable to update payment status" }, 500);
    }

    return jsonResponse({
      success: newStatus === "completed",
      status: newStatus,
      message:
        newStatus === "completed"
          ? "Payment successfully verified"
          : newStatus === "processing"
          ? "Payment authorized but not captured yet"
          : newStatus === "failed"
          ? "Payment failed"
          : "Payment is not yet captured",
    });
  } catch (error) {
    console.error(
      "verify-payment-signature failed:",
      error instanceof Error ? error.message : "Unknown error",
    );

    return jsonResponse({ error: "Unable to verify payment" }, 500);
  }
});
