import React, { useEffect, useState } from "react";
import { useDispatch } from "react-redux";
import KeplerGl from "@kepler.gl/components";
import { addDataToMap } from "@kepler.gl/actions";
import { processRowObject } from "@kepler.gl/processors";

const API = import.meta.env.VITE_API_URL || "http://localhost:8000";
const TOKEN = import.meta.env.VITE_MAPBOX_TOKEN;

const get = async (path) => {
  const r = await fetch(`${API}${path}`);
  if (!r.ok) throw new Error(`${path}: ${r.status}`);
  return r.json();
};

export default function App() {
  const dispatch = useDispatch();
  const [size, setSize] = useState({ w: window.innerWidth, h: window.innerHeight - 76 });
  const [stats, setStats] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    const f = () => setSize({ w: window.innerWidth, h: window.innerHeight - 76 });
    window.addEventListener("resize", f);
    return () => window.removeEventListener("resize", f);
  }, []);

  useEffect(() => {
    (async () => {
      try {
        const [pings, stores, multi] = await Promise.all([get("/api/pings?limit=20000"), get("/api/stores"), get("/api/cannibalization")]);
        setStats(multi);
        dispatch(addDataToMap({
          datasets: [
            { info: { id: "pings", label: "GPS pings" }, data: processRowObject(pings) },
            { info: { id: "stores", label: "Stores" }, data: processRowObject(stores) },
          ],
          options: { centerMap: true, readOnly: false },
          config: {
            visState: {
              layers: [
                { type: "heatmap", config: { dataId: "pings", label: "Ping density", columns: { lat: "latitude", lng: "longitude" }, isVisible: true } },
                { type: "point", config: { dataId: "stores", label: "Stores", columns: { lat: "store_latitude", lng: "store_longitude" },
                    isVisible: true, visConfig: { radius: 18, opacity: 0.9, colorRange: { name: "custom", type: "sequential", category: "Custom", colors: ["#17B3A6"] } } } },
              ],
            },
          },
        }));
      } catch (e) {
        setError(String(e.message || e));
      }
    })();
  }, [dispatch]);

  return (
    <div style={{ height: "100%", display: "flex", flexDirection: "column" }}>
      <div style={{ height: 76, background: "linear-gradient(90deg,#063B5E,#0B7F8F)", color: "#fff", display: "flex", alignItems: "center", gap: 28, padding: "0 20px" }}>
        <div><div style={{ fontSize: 20, fontWeight: 700 }}>GeoPulse</div><div style={{ fontSize: 12, opacity: 0.85 }}>Kepler.gl map dashboard</div></div>
        {stats && (<>
          <Stat label="Unique devices" value={Number(stats.unique_devices).toLocaleString()} />
          <Stat label="Multi-store devices" value={Number(stats.multi_store_devices).toLocaleString()} />
          <Stat label="Multi-store share" value={`${stats.multi_store_pct}%`} />
        </>)}
        {error && <div style={{ background: "#B42318", padding: "6px 12px", borderRadius: 8, fontSize: 13 }}>Could not load data: {error}</div>}
      </div>
      <KeplerGl id="geopulse" mapboxApiAccessToken={TOKEN} width={size.w} height={size.h} />
    </div>
  );
}

const Stat = ({ label, value }) => (
  <div><div style={{ fontSize: 11, opacity: 0.8 }}>{label}</div><div style={{ fontSize: 20, fontWeight: 700 }}>{value}</div></div>
);
