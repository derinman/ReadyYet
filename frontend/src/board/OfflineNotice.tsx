const timeFormat = new Intl.DateTimeFormat("zh-TW", { hour: "2-digit", minute: "2-digit", second: "2-digit" });

/** Shown when the Board can't reach the server: the Tickets below may be stale. */
export default function OfflineNotice({ updatedAt }: { updatedAt: Date | null }) {
  return (
    <p role="alert" className="rounded-xl border border-red-400 bg-red-950/50 p-3 text-red-200">
      無法連線到伺服器，畫面可能不是最新的。
      {updatedAt ? `最後更新：${timeFormat.format(updatedAt)}。` : "尚未成功更新。"}
      請走回攤位確認。
    </p>
  );
}
