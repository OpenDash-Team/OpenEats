import { useEffect, useState, type FormEvent } from 'react'
import { Badge, Button, Card, Form } from 'react-bootstrap'
import { cancelOrder } from '../../api/cancelOrder'
import { updateOrderStatus } from '../../api/updateOrderStatus'
import CreateDeliveryModal from './CreateDeliveryModal'
import { fetchOrderDelivery } from '../../api/fetchOrderDelivery'
import { ApiError, request } from '../../api/request'

interface RestaurantOrderCardProps {
    order: Order;
    disabled: boolean;
    onUpdated: (order: Order) => void;
    onRefresh: () => void;
}

const stages = [
    { status: 'placed', label: 'Placed' },
    { status: 'preparing', label: 'Preparing' },
    { status: 'ready_for_delivery', label: 'Ready for delivery' },
    { status: 'assign_driver', label: 'Assign driver' },
    { status: 'out_for_delivery', label: 'Out for delivery' },
    { status: 'delivered', label: 'Delivered' },
] as const;

const RestaurantOrderCard = ({ order, disabled, onUpdated, onRefresh }: RestaurantOrderCardProps) => {
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState('');
    const [cancelling, setCancelling] = useState(false);
    const [reason, setReason] = useState('');
    const [showDelivery, setShowDelivery] = useState(false);
    const [delivery, setDelivery] = useState<Delivery | null>(null);
    const [deliveryLoading, setDeliveryLoading] = useState(false);
    const nextStatus = order.status === 'placed' ? 'preparing' : order.status === 'preparing' ? 'ready_for_delivery' : null;
    const nextStage = nextStatus ?? (order.status === 'ready_for_delivery' ? (delivery?.status === 'assigned' ? 'out_for_delivery' : 'assign_driver') : order.status === 'out_for_delivery' && delivery?.status === 'picked_up' ? 'delivered' : null);
    const canCancel = ['placed', 'preparing', 'ready_for_delivery'].includes(order.status);

    useEffect(() => {
        if (order.status !== 'ready_for_delivery' && order.status !== 'out_for_delivery') return;
        let active = true;
        setDeliveryLoading(true);
        fetchOrderDelivery(order.id).then((result) => {
            if (active) setDelivery(result);
        }).catch((cause) => {
            if (!active) return;
            setDelivery(null);
            if (!(cause instanceof ApiError && cause.status === 404)) setError('Could not load delivery information.');
        }).finally(() => {
            if (active) setDeliveryLoading(false);
        });
        return () => { active = false; };
    }, [order.id, order.status]);

    const updateDelivery = async (status: 'picked_up' | 'delivered') => {
        if (!delivery || busy || disabled) return;
        setBusy(true);
        setError('');
        try {
            await request<Delivery>(`/deliveries/${encodeURIComponent(delivery.id)}/status`, {
                method: 'PATCH',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ status }),
            });
            onRefresh();
        } catch (cause) {
            setError(cause instanceof Error ? cause.message : 'Could not update delivery.');
        } finally {
            setBusy(false);
        }
    };

    const advance = async () => {
        if (!nextStatus || busy || disabled) return;
        setBusy(true);
        setError('');
        try {
            onUpdated(await updateOrderStatus(order.id, nextStatus));
        } catch (cause) {
            setError(cause instanceof Error ? cause.message : 'Could not update order.');
        } finally {
            setBusy(false);
        }
    };

    const cancel = async (event: FormEvent<HTMLFormElement>) => {
        event.preventDefault();
        if (busy || disabled || !reason.trim()) return;
        setBusy(true);
        setError('');
        try {
            onUpdated(await cancelOrder(order.id, reason.trim()));
            setCancelling(false);
            setReason('');
        } catch (cause) {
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
                        <Card.Title className="fs-6">Order {order.id}</Card.Title>
                        <Card.Text className="fs-8 text-secondary-emphasis">{new Date(order.createdAt).toLocaleString()}</Card.Text>
                    </div>
                    <Badge bg="secondary" className="align-self-start">{order.status.replaceAll('_', ' ').replace(/^./, (letter) => letter.toUpperCase())}</Badge>
                </div>
                {order.items.map((item) => <div key={item.menuItemId} className="d-flex justify-content-between gap-3 fs-7"><span>{item.quantity} × {item.name}</span><span>{item.lineTotal} {order.currency}</span></div>)}
                <p className="fs-7 fw-bold mt-3 mb-1">Total: {order.total} {order.currency}</p>
                <p className="fs-7 text-secondary-emphasis mb-3">Delivery address: {order.deliveryAddress}</p>
                {order.status !== 'cancelled' && <div className="d-flex flex-wrap align-items-center column-gap-1 row-gap-3 mb-3" aria-label="Order progress">
                    {stages.map((stage, index) => (
                        <div key={stage.status} className="d-flex align-items-center gap-1 flex-shrink-0">
                            {index > 0 && <span className="text-secondary" aria-hidden="true">→</span>}
                            <Button
                                size="sm"
                                variant={order.status === stage.status ? 'success' : stage.status === nextStage || (stage.status === 'assign_driver' && order.status === 'ready_for_delivery' && delivery?.status === 'assigned') ? 'outline-success' : 'outline-secondary'}
                                className={order.status === stage.status ? 'opacity-100 fw-bold' : (stage.status === nextStage || (stage.status === 'assign_driver' && order.status === 'ready_for_delivery' && delivery?.status === 'assigned')) && !disabled && !busy ? 'opacity-100' : 'opacity-50'}
                                disabled={(stage.status !== nextStage && !(stage.status === 'assign_driver' && order.status === 'ready_for_delivery' && delivery?.status === 'assigned')) || busy || disabled || (deliveryLoading && ['assign_driver', 'out_for_delivery', 'delivered'].includes(stage.status))}
                                aria-current={order.status === stage.status ? 'step' : undefined}
                                onClick={() => {
                                    if (stage.status === 'assign_driver') setShowDelivery(true);
                                    else if (stage.status === 'out_for_delivery') void updateDelivery('picked_up');
                                    else if (stage.status === 'delivered') void updateDelivery('delivered');
                                    else void advance();
                                }}
                            >
                                {stage.status === 'assign_driver' && delivery?.status === 'assigned' ? 'Change driver' : stage.label}
                            </Button>
                        </div>
                    ))}
                </div>}
                <div className="d-flex flex-wrap gap-2">
                    {canCancel && !cancelling && <Button variant="outline-danger" size="sm" disabled={busy || disabled} onClick={() => setCancelling(true)}>Cancel order</Button>}
                </div>
                {cancelling && <Form className="mt-3" onSubmit={(event) => void cancel(event)}>
                    <Form.Group controlId={`reason-${order.id}`}>
                        <Form.Label className="fs-7">Cancellation reason</Form.Label>
                        <Form.Control value={reason} onChange={(event) => setReason(event.target.value)} required maxLength={500} disabled={busy || disabled} />
                    </Form.Group>
                    <div className="d-flex gap-2 mt-2">
                        <Button type="submit" variant="danger" size="sm" disabled={busy || disabled || !reason.trim()}>{busy ? 'Cancelling...' : 'Confirm cancellation'}</Button>
                        <Button type="button" variant="outline-secondary" size="sm" disabled={busy} onClick={() => setCancelling(false)}>Keep order</Button>
                    </div>
                </Form>}
                {error && <div className="mt-3"><p role="alert" className="text-danger fs-7 mb-1">{error}</p><Button variant="link" size="sm" className="p-0" onClick={onRefresh}>Refresh orders</Button></div>}
            </Card.Body>
            <CreateDeliveryModal show={showDelivery} orderId={order.id} disabled={disabled} onClose={() => setShowDelivery(false)} onChanged={onRefresh} />
        </Card>
    );
};

export default RestaurantOrderCard
