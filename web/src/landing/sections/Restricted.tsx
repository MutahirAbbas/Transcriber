/** The notice beside each sign-in button: this is a private tool, not an open sign-up. */
export function Restricted({ className = '' }: { className?: string }) {
  return (
    <p className={`m-0 flex items-center gap-2 text-md ${className}`}>
      <svg
        aria-hidden="true"
        viewBox="0 0 24 24"
        className="h-4 w-4 shrink-0 fill-none stroke-current [stroke-linecap:round] [stroke-linejoin:round] [stroke-width:1.8]"
      >
        <rect x="5" y="10.5" width="14" height="10" rx="2.5" />
        <path d="M8.5 10.5V7.5a3.5 3.5 0 0 1 7 0v3" />
      </svg>
      Authorized personnel only
    </p>
  )
}
