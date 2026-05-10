import { motion } from "framer-motion";

function SkeletonBlock({ w, h }: { w?: string; h?: string }) {
  return (
    <motion.div
      className="skeleton-block"
      style={{ width: w ?? "100%", height: h ?? "14px" }}
      animate={{ opacity: [0.4, 0.8, 0.4] }}
      transition={{ duration: 1.6, repeat: Infinity, ease: "easeInOut" }}
    />
  );
}

function SkeletonCard() {
  return (
    <div className="card" style={{ marginBottom: 10 }}>
      <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 10 }}>
        <SkeletonBlock w="65%" h="18px" />
        <SkeletonBlock w="36px" h="28px" />
      </div>
      <SkeletonBlock w="40%" h="12px" />
      <div style={{ marginTop: 12, display: "flex", flexDirection: "column", gap: 6 }}>
        <SkeletonBlock w="95%" />
        <SkeletonBlock w="88%" />
        <SkeletonBlock w="72%" />
      </div>
    </div>
  );
}

export function DigestSkeleton() {
  return (
    <>
      <div style={{ marginBottom: 16 }}>
        <SkeletonBlock w="200px" h="28px" />
      </div>
      {[0, 1, 2, 3].map((i) => (
        <SkeletonCard key={i} />
      ))}
    </>
  );
}
