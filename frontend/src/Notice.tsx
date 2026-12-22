import type { ReactNode } from "react";

interface Props {
  children: ReactNode;
  onRetry?: () => void;
}

/** Stands where content would be: while it loads, when there is none, when it failed to load. */
export function Notice({ children, onRetry }: Props) {
  return (
    <div
      role={onRetry ? "alert" : "status"}
      className="grid justify-items-start gap-4 px-5 py-6 text-muted"
    >
      <p>{children}</p>
      {onRetry && (
        <button type="button" className="button border border-forest text-forest" onClick={onRetry}>
          Erneut versuchen
        </button>
      )}
    </div>
  );
}
