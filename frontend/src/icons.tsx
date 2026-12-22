import type { ReactNode } from "react";

function Icon({ children }: { children: ReactNode }) {
  return (
    <svg
      viewBox="0 0 20 20"
      className="size-5 shrink-0"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      aria-hidden="true"
    >
      {children}
    </svg>
  );
}

export function TrayIcon() {
  return (
    <Icon>
      <path d="M2 11h5l1 2h4l1-2h5v6H2z" />
      <path d="m6 5 3 3 5-6" className="stroke-gold" />
    </Icon>
  );
}

export function CheckIcon() {
  return (
    <Icon>
      <path d="m3 11 5 5 9-12" />
    </Icon>
  );
}

export function BackIcon() {
  return (
    <Icon>
      <path d="M12 4 6 10l6 6" />
    </Icon>
  );
}

export function DocumentIcon() {
  return (
    <Icon>
      <path d="M4 2h8l4 4v12H4zM12 2v4h4M7 10h6M7 14h6" />
    </Icon>
  );
}
