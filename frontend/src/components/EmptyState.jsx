import { ActivityIcon } from "./icons";

export default function EmptyState({ icon, title, description, actionLabel, onAction }) {
  const IconComp = icon || ActivityIcon;
  return (
    <div className="empty-state page-enter">
      <div className="empty-icon-wrap empty-float">
        <IconComp size={24} />
      </div>
      <h3 style={{ fontSize: "1.05rem" }}>{title}</h3>
      {description && (
        <p className="text-muted-pp mt-2 mb-0 mx-auto" style={{ maxWidth: 420 }}>
          {description}
        </p>
      )}
      {actionLabel && onAction && (
        <button type="button" className="btn-pp btn-pp-primary mt-4" onClick={onAction}>
          {actionLabel}
        </button>
      )}
    </div>
  );
}
