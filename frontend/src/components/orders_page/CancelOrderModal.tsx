import { Button, Modal } from 'react-bootstrap'

interface CancelOrderModalProps {
    show: boolean;
    busy: boolean;
    error: string;
    statusChanged: boolean;
    onClose: () => void;
    onConfirm: () => void;
}

const CancelOrderModal = ({ show, busy, error, statusChanged, onClose, onConfirm }: CancelOrderModalProps) => (
    <Modal show={show} onHide={onClose} backdrop={busy ? 'static' : true} keyboard={!busy} data-bs-theme="dark" centered>
        <Modal.Header closeButton={!busy}>
            <Modal.Title>Cancel this order?</Modal.Title>
        </Modal.Header>
        <Modal.Body>
            This action cannot be undone.
            {error && <p role="alert" className="text-danger mt-3 mb-0">{error}</p>}
        </Modal.Body>
        <Modal.Footer>
            <Button variant="secondary" onClick={onClose} disabled={busy}>Keep order</Button>
            {!statusChanged && <Button variant="danger" onClick={onConfirm} disabled={busy}>
                {busy ? 'Cancelling...' : 'Cancel order'}
            </Button>}
        </Modal.Footer>
    </Modal>
)

export default CancelOrderModal
