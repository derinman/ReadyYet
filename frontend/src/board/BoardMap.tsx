import type { MapPin } from "./api";

/** The Market's Map: the Organizer's picture with a pin per Vendor the Customer
 * holds a live Ticket from. Pin x and y are fractions of the picture, so pins stay
 * in place at any width. The highlighted pin grows and shows its Vendor's name.
 * Vendor names are React text (escaped); no raw HTML. */
export default function BoardMap({
  picture,
  pins,
  highlightedVendorId,
  onSelect,
}: {
  picture: string;
  pins: MapPin[];
  highlightedVendorId: number | null;
  onSelect: (vendorId: number) => void;
}) {
  return (
    <section aria-label="市場地圖" className="flex flex-col gap-2">
      <h2 className="text-lg font-semibold">攤位地圖</h2>
      <div className="relative w-full overflow-hidden rounded-2xl border border-neutral-700 bg-neutral-900">
        <img src={picture} alt="市場平面圖" className="block h-auto w-full select-none" draggable={false} />
        {pins.map((pin) => (
          <Pin
            key={pin.vendor_id}
            pin={pin}
            highlighted={pin.vendor_id === highlightedVendorId}
            onSelect={onSelect}
          />
        ))}
      </div>
      {pins.length > 0 && (
        <p className="text-sm text-neutral-400">點選 Ticket 可在地圖上標出攤位。</p>
      )}
    </section>
  );
}

function Pin({
  pin,
  highlighted,
  onSelect,
}: {
  pin: MapPin;
  highlighted: boolean;
  onSelect: (vendorId: number) => void;
}) {
  return (
    <button
      type="button"
      onClick={() => onSelect(pin.vendor_id)}
      aria-label={pin.vendor_name}
      aria-pressed={highlighted}
      title={pin.vendor_name}
      style={{ left: `${pin.x * 100}%`, top: `${pin.y * 100}%` }}
      className={`absolute flex -translate-x-1/2 -translate-y-1/2 flex-col items-center p-2 ${
        highlighted ? "z-10" : ""
      }`}
    >
      <span
        className={`block rounded-full border-2 border-white shadow-lg transition-all ${
          highlighted ? "size-7 bg-amber-400 ring-4 ring-amber-400/50" : "size-4 bg-rose-500"
        }`}
      />
      {highlighted && (
        <span className="mt-1 max-w-[9rem] truncate rounded-md bg-neutral-950/90 px-2 py-0.5 text-sm font-semibold text-amber-300">
          {pin.vendor_name}
        </span>
      )}
    </button>
  );
}
