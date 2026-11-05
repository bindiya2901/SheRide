import { serve } from "https://deno.land/std@0.224.0/http/server.ts";
import { createClient } from "https://esm.sh/@supabase/supabase-js@2";

const corsHeaders = {
  "Access-Control-Allow-Origin": Deno.env.get("APP_ORIGIN") ?? "*",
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

    const supabaseUrl = Deno.env.get("SUPABASE_URL");
    const anonKey = Deno.env.get("SUPABASE_ANON_KEY");
    const serviceRoleKey = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY");
    const keyId = Deno.env.get("RAZORPAY_KEY_ID");
    const keySecret = Deno.env.get("RAZORPAY_KEY_SECRET");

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

    const { data: authData, error: authError } =
      await userClient.auth.getUser();

    if (authError || !authData.user) {
      return jsonResponse({ error: "Invalid session" }, 401);
    }

    const body = await req.json();
    const rideId = body?.ride_id;

    if (
      typeof rideId !== "string" ||
      !/^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i.test(
        rideId,
      )
    ) {
      return jsonResponse({ error: "A valid ride_id is required" }, 400);
    }

    const admin = createClient(supabaseUrl, serviceRoleKey, {
      auth: { persistSession: false, autoRefreshToken: false },
    });

    /*
     * Assumption: profiles.id equals auth.users.id.
     * Verify this mapping against your real data before deploying.
     */
    const { data: profile, error: profileError } = await admin
      .from("profiles")
      .select("id")
      .eq("id", authData.user.id)
      .maybeSingle();

    if (profileError) {
      console.error("Profile query failed:", profileError.message);
      return jsonResponse({ error: "Unable to verify profile" }, 500);
    }

    if (!profile) {
      return jsonResponse({ error: "Rider profile not found" }, 403);
    }

    // Read the ride and verify ownership.
    const { data: ride, error: rideError } = await admin
      .from("rides")
      .select("id,rider_id,estimated_fare,actual_fare,status")
      .eq("id", rideId)
      .eq("rider_id", profile.id)
      .maybeSingle();

    if (rideError) {
      console.error("Ride query failed:", rideError.message);
      return jsonResponse({ error: "Unable to retrieve ride" }, 500);
    }

    if (!ride) {
      return jsonResponse(
        { error: "Ride not found or not owned by this rider" },
        404,
      );
    }

    if (ride.status !== "completed") {
      return jsonResponse(
        { error: "Only completed rides can be paid for" },
        409,
      );
    }

    // Never accept the fare from the Flutter client.
    const fare = Number(ride.actual_fare ?? ride.estimated_fare);

    if (!Number.isFinite(fare) || fare <= 0) {
      return jsonResponse({ error: "Invalid ride fare" }, 400);
    }

    const amountPaise = Math.round(fare * 100);

    if (!Number.isSafeInteger(amountPaise) || amountPaise <= 0) {
      return jsonResponse({ error: "Invalid payment amount" }, 400);
    }

    // Reuse a matching unpaid order when one already exists.
    const { data: existing, error: existingError } = await admin
      .from("payments")
      .select("id,amount,currency,status,provider_order_id")
      .eq("ride_id", ride.id)
      .eq("rider_id", profile.id)
      .eq("provider", "razorpay")
      .in("status", ["pending", "processing"])
      .not("provider_order_id", "is", null)
      .order("created_at", { ascending: false })
      .limit(1)
      .maybeSingle();

    if (existingError) {
      console.error("Payment lookup failed:", existingError.message);
      return jsonResponse({ error: "Unable to check existing payments" }, 500);
    }

    if (existing?.provider_order_id) {
      if (
        existing.currency !== "INR" ||
        Math.round(Number(existing.amount) * 100) !== amountPaise
      ) {
        return jsonResponse(
          { error: "Existing payment amount differs from the current fare" },
          409,
        );
      }

      return jsonResponse({
        success: true,
        payment_id: existing.id,
        order_id: existing.provider_order_id,
        amount: amountPaise,
        currency: "INR",
        key_id: keyId,
      });
    }

    // Create the Razorpay order server-side.
    const razorpayResponse = await fetch(
      "https://api.razorpay.com/v1/orders",
      {
        method: "POST",
        headers: {
          Authorization: "Basic " + btoa(keyId + ":" + keySecret),
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          amount: amountPaise,
          currency: "INR",
          receipt: "ride_" + ride.id + "_" + crypto.randomUUID().slice(0, 8),
          notes: {
            ride_id: ride.id,
            rider_profile_id: profile.id,
          },
        }),
      },
    );

    const razorpayOrder = await razorpayResponse.json();

    if (!razorpayResponse.ok || !razorpayOrder?.id) {
      console.error("Razorpay order request failed:", razorpayResponse.status);
      return jsonResponse({ error: "Razorpay order creation failed" }, 502);
    }

    // Use the actual columns and valid enum value in your database.
    const { data: payment, error: insertError } = await admin
      .from("payments")
      .insert({
        ride_id: ride.id,
        rider_id: profile.id,
        amount: fare,
        currency: "INR",
        status: "pending",
        payment_method: "razorpay",
        provider: "razorpay",
        provider_order_id: razorpayOrder.id,
      })
      .select("id")
      .single();

    if (insertError || !payment) {
      console.error("Payment insert failed:", insertError?.message);
      return jsonResponse(
        {
          error:
            "Order was created at Razorpay but the local payment record failed. Check the database before retrying.",
        },
        500,
      );
    }

    return jsonResponse({
      success: true,
      payment_id: payment.id,
      order_id: razorpayOrder.id,
      amount: razorpayOrder.amount,
      currency: razorpayOrder.currency,
      key_id: keyId,
    });
  } catch (error) {
    console.error(
      "create-razorpay-order failed:",
      error instanceof Error ? error.message : "Unknown error",
    );

    return jsonResponse({ error: "Unable to create payment order" }, 500);
  }
});
