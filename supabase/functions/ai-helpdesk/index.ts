// Supabase Edge Function: ai-helpdesk
// Serves contextual mobility, safety, driving lesson and SheFix queries securely

import { serve } from "https://deno.land/std@0.168.0/http/server.ts";

const corsHeaders = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type",
};

serve(async (req) => {
  if (req.method === "OPTIONS") {
    return new Response("ok", { headers: corsHeaders });
  }

  try {
    const { message } = await req.json();
    if (!message) {
      return new Response(JSON.stringify({ error: "Message is required" }), {
        status: 400,
        headers: { ...corsHeaders, "Content-Type": "application/json" },
      });
    }

    const q = message.toLowerCase();
    let reply = "I am your SheRide Safety & Mobility Assistant. How can I assist you with rides, safety, driving lessons, or SheFix?";

    if (q.includes("sos") || q.includes("danger") || q.includes("help")) {
      reply = "🚨 IMMEDIATE SAFETY: Tap the red SOS button immediately to notify your emergency contacts and share live coordinates with our admin team. If in urgent danger, please dial 112 directly.";
    } else if (q.includes("guardian") || q.includes("deviation") || q.includes("stop")) {
      reply = "🛡️ Trip Guardian monitors route deviation and prolonged stops using heuristic R = 0.5*Dn + 0.3*Sn + 0.2*Tn. If R >= 0.40, a safety check-in prompt appears.";
    } else if (q.includes("fare") || q.includes("price")) {
      reply = "💳 SheRide Fares: Base Fare + (Distance km * Rate/km) + (Duration min * Rate/min). Auto: ₹20 base + ₹10/km (Min ₹30). Bike: ₹15 base + ₹8/km. Car: ₹30 base + ₹14/km.";
    } else if (q.includes("shefix") || q.includes("tyre") || q.includes("battery")) {
      reply = "🔧 SheFix: Visit the SheFix tab for emergency puncture steps and battery jump-start order (RED to +, then BLACK to engine ground metal).";
    }

    return new Response(JSON.stringify({
      reply,
      role: "assistant",
      timestamp: new Date().toISOString(),
      disclaimer: "Advisory platform assistant. In immediate danger, call 112.",
    }), {
      headers: { ...corsHeaders, "Content-Type": "application/json" },
    });
  } catch (err) {
    return new Response(JSON.stringify({ error: err.message }), {
      status: 500,
      headers: { ...corsHeaders, "Content-Type": "application/json" },
    });
  }
});
