export default function UpgradePopup({
  show,
  onClose,
  onStatus,
  onUpgrade,
  step,
  message
}) {
  if (!show) return null;

  return (
    <div className="pi-popup-overlay show">
      <div className="pi-popup-dialog">
        <div className="pi-popup-content">

          <div className="pi-popup-header">
            <button className="pi-popup-close" onClick={onClose}>×</button>
          </div>

          <div className="pi-popup-body">
            <p>Please check all PIs are connected or not</p>
            {message && <p className="text-muted mt-2">{message}</p>}
          </div>

          <div className="pi-popup-footer">
            {step !== "ready" && (
              <button className="pi-popup-btn" onClick={onStatus}>
                STATUS
              </button>
            )}

            {step === "ready" && (
              <button
                className="pi-popup-btn btn-success"
                onClick={() => {
                  onUpgrade();
                  onClose();
                }}
              >
                UPGRADE
              </button>
            )}
          </div>

        </div>
      </div>
    </div>
  );
}
