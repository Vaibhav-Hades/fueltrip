/** Small inline icon set (no external icon fonts; works offline in the WebView). */
const p = { fill: "none", stroke: "currentColor", strokeWidth: 2, strokeLinecap: "round" as const, strokeLinejoin: "round" as const };

export const MotorcycleIcon = (props: { className?: string }) => (
  <svg viewBox="0 0 24 24" className={props.className ?? "h-6 w-6"} aria-hidden="true" {...p}>
    <circle cx="5" cy="17" r="3" /><circle cx="19" cy="17" r="3" /><path d="M8 17h5l3-6h-4l-2-3H7m9 3 3 6M12 8h3" />
  </svg>
);
export const ScooterIcon = (props: { className?: string }) => (
  <svg viewBox="0 0 24 24" className={props.className ?? "h-6 w-6"} aria-hidden="true" {...p}>
    <circle cx="6" cy="17" r="2.5" /><circle cx="18" cy="17" r="2.5" /><path d="M8.5 17h7M15 6h2l1 8M6 14.5V12h7l2 5" />
  </svg>
);
export const CarIcon = (props: { className?: string }) => (
  <svg viewBox="0 0 24 24" className={props.className ?? "h-6 w-6"} aria-hidden="true" {...p}>
    <path d="M3 13l2-5a2 2 0 0 1 2-1h10a2 2 0 0 1 2 1l2 5v4h-2M3 13v4h2m-2-4h18M7 17h10" /><circle cx="7" cy="17" r="2" /><circle cx="17" cy="17" r="2" />
  </svg>
);
export const PinIcon = (props: { className?: string }) => (
  <svg viewBox="0 0 24 24" className={props.className ?? "h-5 w-5"} aria-hidden="true" {...p}>
    <path d="M12 21s-7-6.2-7-11a7 7 0 0 1 14 0c0 4.8-7 11-7 11z" /><circle cx="12" cy="10" r="2.5" />
  </svg>
);
export const CrosshairIcon = (props: { className?: string }) => (
  <svg viewBox="0 0 24 24" className={props.className ?? "h-5 w-5"} aria-hidden="true" {...p}>
    <circle cx="12" cy="12" r="7" /><path d="M12 2v3M12 19v3M2 12h3M19 12h3" /><circle cx="12" cy="12" r="2" />
  </svg>
);
export const FuelIcon = (props: { className?: string }) => (
  <svg viewBox="0 0 24 24" className={props.className ?? "h-5 w-5"} aria-hidden="true" {...p}>
    <path d="M4 21V5a2 2 0 0 1 2-2h6a2 2 0 0 1 2 2v16M3 21h12M14 9h2a2 2 0 0 1 2 2v5a1.5 1.5 0 0 0 3 0V8l-3-3M7 7h4" />
  </svg>
);
export const SwapIcon = (props: { className?: string }) => (
  <svg viewBox="0 0 24 24" className={props.className ?? "h-5 w-5"} aria-hidden="true" {...p}>
    <path d="M7 4v16M3 8l4-4 4 4M17 20V4M13 16l4 4 4-4" />
  </svg>
);
export const ArrowLeftIcon = (props: { className?: string }) => (
  <svg viewBox="0 0 24 24" className={props.className ?? "h-5 w-5"} aria-hidden="true" {...p}><path d="M15 18l-6-6 6-6" /></svg>
);
export const CloseIcon = (props: { className?: string }) => (
  <svg viewBox="0 0 24 24" className={props.className ?? "h-5 w-5"} aria-hidden="true" {...p}><path d="M6 6l12 12M18 6 6 18" /></svg>
);
