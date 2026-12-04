import { Badge, Button, Card } from 'react-bootstrap'
import { useState } from 'react'
import CancelOrderModal from './CancelOrderModal'
import { ApiError } from '../../api/request'

interface OrderCardProps {
    restaurant: string;
    date: string;
    deliveryAddress: string;
    status: Order['status'];
    items: string[];
    total: string;
    currency: string;
    onCancel: () => Promise<void>;
}

const statusBadges: Record<Order['status'], { label: string; bg: string }> = {
    placed: { label: 'Placed', bg: 'secondary' },
    preparing: { label: 'Preparing', bg: 'primary' },
    ready: { label: 'Ready for delivery', bg: 'info' },
    ready_for_delivery: { label: 'Ready for delivery', bg: 'info' },
    out_for_delivery: { label: 'Out for delivery', bg: 'primary' },
    delivered: { label: 'Delivered', bg: 'success' },
    cancelled: { label: 'Cancelled', bg: 'danger' },
};

const OrderCard = (props: OrderCardProps) => {
    const [showConfirmation, setShowConfirmation] = useState(false);
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState('');
    const [statusChanged, setStatusChanged] = useState(false);
    const badge = statusBadges[props.status];

    const confirmCancellation = async () => {
        if (busy) return;
        setBusy(true);
        setError('');
        try {
            await props.onCancel();
            setShowConfirmation(false);
        } catch (cause) {
            if (cause instanceof ApiError && cause.status === 409) setStatusChanged(true);
            setError(cause instanceof Error ? cause.message : 'Could not cancel order.');
        } finally {
            setBusy(false);
        }
    };
    return (
        <Card>
            <Card.Body>
                <div className="d-flex justify-content-between gap-3 mb-3">
                    <div>
                        <Card.Title className="fs-6 fw-bold">{props.restaurant}</Card.Title>
                        <Card.Text className="fs-8 text-secondary-emphasis">{props.date}</Card.Text>
                    </div>
                    <Badge bg={badge.bg} className="align-self-start">{badge.label}</Badge>
                </div>

                <div className="d-flex justify-content-between gap-3 fs-7">
                    <span className="text-secondary-emphasis">{props.items.join(', ')}</span>
                    <span className="fw-bold">{props.total} {props.currency}</span>
                </div>
                <div className="mt-3">
                    <div className="fs-8 text-secondary-emphasis">Delivery address</div>
                    <div className="fs-7">{props.deliveryAddress}</div>
                </div>
                {props.status === 'placed' && !statusChanged && (
                    <Button variant="outline-danger" size="sm" className="mt-3" onClick={() => { setError(''); setShowConfirmation(true); }}>
                        Cancel order
                    </Button>
                )}
            </Card.Body>
            <CancelOrderModal show={showConfirmation} busy={busy} error={error} statusChanged={statusChanged} onClose={() => setShowConfirmation(false)} onConfirm={confirmCancellation} />
        </Card>
    )
}

export default OrderCard
