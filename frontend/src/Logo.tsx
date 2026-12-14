/**
 * The 好了沒 logo (public/logo.svg), shown in front of the "好了沒" wordmark.
 * Decorative: the wordmark next to it already names the product.
 */
export default function Logo({ className = "size-8" }: { className?: string }) {
  return <img src="/logo.svg" alt="" aria-hidden="true" className={className} />;
}
