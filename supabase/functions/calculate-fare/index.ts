// Supabase Edge Function: calculate-fare
// Authoritative backend fare estimation with vehicle rates & surge

import { serve } from "https://deno.land/std@0.168.0/http/server.ts";

const corsHeaders = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type",
};

function haversineKm(lat1: number, lon1: number, lat2: number, lon2: number): number {
  const R = 6371.0;
  const toRad = (x: number) => (x * Math.PI) / 180.0;
  const dLat = toRad(lat2 - lat1);
  const dLon = toRad(lon2 - lon1);
  const a =
    Math.sin(dLat / 2) * Math.sin(dLat / 2) +
    Math.cos(toRad(lat1)) * Math.cos(toRad(lat2)) * Math.sin(dLon / 2) * Math.sin(dLon / 2);
  const c = 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
  return R * c;
}

serve(async (req) => {
  if (req.method === "OPTIONS") {
    return new Response("ok", { headers: corsHeaders });
  }

  try {
    const { vehicle_type, pickup_lat, pickup_lon, dest_lat, dest_lon } = await req.json();

    const distanceKm = haversineKm(pickup_lat, pickup_lon, dest_lat, dest_lon);
    const durationMins = Math.max((distanceKm / 25.0) * 60.0, 5.0);

    const rates: Record<string, { base: number; perKm: number; perMin: number; minFare: number }> = {
      bike: { base: 15.0, perKm: 8.0, perMin: 1.0, minFare: 25.0 },
      auto: { base: 20.0, perKm: 10.0, perMin: 1.0, minFare: 30.0 },
      car: { base: 30.0, perKm: 14.0, perMin: 1.5, minFare: 50.0 },
    };

    const rate = rates[vehicle_type?.toLowerCase()] || rates.auto;
    const rawEstimate = rate.base + (distanceKm * rate.perKm) + (durationMins * rate.perMin);
    const finalFare = Math.round(Math.max(rawEstimate, rate.minFare) * 100) / 100;

    return new Response(JSON.stringify({
      vehicle_type: vehicle_type || "auto",
      distance_km: Math.round(distanceKm * 100) / 100,
      duration_mins: Math.round(durationMins * 10) / 10,
      estimated_fare: finalFare,
      currency: "INR",
      formula: "Estimated Fare = Base Fare + (Distance * Rate/km) + (Duration * Rate/min)",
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
