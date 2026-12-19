import { useEffect, useRef, useState } from "react";

/**
 * Segmented tab control with a smoothly sliding active indicator pill.
 */
export default function SegmentedTabs({ options = [], value, onChange, ariaLabel = "Tabs" }) {
  const containerRef = useRef(null);
  const [indicator, setIndicator] = useState({ left: 3, width: 0 });

  useEffect(() => {
    const idx = options.findIndex((o) => o.value === value);
    const btn = containerRef.current?.querySelectorAll("button")[idx];
    if (btn) {
      setIndicator({ left: btn.offsetLeft, width: btn.offsetWidth });
    }
  }, [value, options]);

  return (
    <div className="segmented-tabs" ref={containerRef} role="tablist" aria-label={ariaLabel}>
      {indicator.width > 0 && (
        <div
          className="segmented-indicator"
          style={{
            transform: `translateX(${indicator.left - 3}px)`,
            width: indicator.width,
          }}
        />
      )}
      {options.map((opt) => (
        <button
          key={String(opt.value)}
          type="button"
          role="tab"
          aria-selected={value === opt.value}
          className={`segmented-tab ${value === opt.value ? "active" : ""}`}
          onClick={() => onChange(opt.value)}
        >
          {opt.label}
        </button>
      ))}
    </div>
  );
}
