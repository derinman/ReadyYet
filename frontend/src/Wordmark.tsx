import Logo from "./Logo";

/** The logo in front of "好了沒". large and medium are the page's h1 (home, Claim
 * page); small is a plain label above another screen's own heading (Vendor screen). */
const SIZES = {
  large: { tag: "h1", text: "gap-3 text-3xl font-bold", logo: "size-10" },
  medium: { tag: "h1", text: "gap-2 text-2xl font-bold", logo: "size-8" },
  small: { tag: "p", text: "gap-2 text-sm font-semibold text-neutral-300", logo: "size-5" },
} as const;

export default function Wordmark({
  size,
  className = "",
}: {
  size: keyof typeof SIZES;
  className?: string;
}) {
  const { tag: Tag, text, logo } = SIZES[size];
  return (
    <Tag className={`flex items-center ${text} ${className}`}>
      <Logo className={logo} />
      好了沒
    </Tag>
  );
}
