import { useEffect, useState, type FormEvent } from 'react'
import { Button, Form, Modal } from 'react-bootstrap'
import { fetchOrderDelivery } from '../../api/fetchOrderDelivery'
import { ApiError, request } from '../../api/request'

interface CreateDeliveryModalProps {
    show: boolean;
    orderId: string;
    disabled: boolean;
    onClose: () => void;
    onChanged: () => void;
}

const CreateDeliveryModal = ({ show, orderId, disabled, onClose, onChanged }: CreateDeliveryModalProps) => {
    const [drivers, setDrivers] = useState<Driver[]>([]);
    const [delivery, setDelivery] = useState<Delivery | null>(null);
    const [driverId, setDriverId] = useState('');
    const [loading, setLoading] = useState(false);
    const [loaded, setLoaded] = useState(false);
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState('');

    useEffect(() => {
        if (!show) return;
        let active = true;
        setLoading(true);
        setLoaded(false);
        setError('');
        setDelivery(null);
        setDriverId('');
        Promise.all([
            request<Driver[]>('/drivers'),
            fetchOrderDelivery(orderId).catch((cause) => {
                if (cause instanceof ApiError && cause.status === 404) return null;
                throw cause;
            }),
        ]).then(([availableDrivers, existingDelivery]) => {
            if (!active) return;
            setDrivers(availableDrivers);
            const activeDelivery = existingDelivery?.status === 'cancelled' || existingDelivery?.status === 'delivered' ? null : existingDelivery;
            setDelivery(activeDelivery);
            setDriverId(activeDelivery?.driverId ?? '');
            setLoaded(true);
        }).catch((cause) => {
            if (active) setError(cause instanceof Error ? cause.message : 'Could not load delivery information.');
        }).finally(() => {
            if (active) setLoading(false);
        });
        return () => { active = false; };
    }, [show, orderId]);

    const submit = async (event: FormEvent<HTMLFormElement>) => {
        event.preventDefault();
        if (busy || loading || disabled || !driverId) return;
        setBusy(true);
        setError('');
        try {
            if (delivery) {
                await request<Delivery>(`/deliveries/${encodeURIComponent(delivery.id)}/driver`, {
                    method: 'PATCH',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ driverId }),
                });
            } else {
                await request<Delivery>('/deliveries', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ orderId, driverId }),
                });
            }
            onChanged();
            onClose();
        } catch (cause) {
            setError(cause instanceof Error ? cause.message : 'Could not save delivery.');
        } finally {
            setBusy(false);
        }
    };

    return (
        <Modal show={show} onHide={onClose} backdrop={busy ? 'static' : true} keyboard={!busy} data-bs-theme="dark" centered>
            <Form onSubmit={(event) => void submit(event)}>
                <Modal.Header closeButton={!busy}><Modal.Title>{delivery ? 'Assign driver' : 'Create delivery'}</Modal.Title></Modal.Header>
                <Modal.Body>
                    {loading ? <p>Loading delivery information...</p> : <>
                        <Form.Group controlId={`delivery-driver-${orderId}`}>
                            <Form.Label>Driver</Form.Label>
                            <Form.Select value={driverId} onChange={(event) => setDriverId(event.target.value)} disabled={busy || disabled}>
                                <option value="">Select a driver</option>
                                {drivers.map((driver) => <option key={driver.id} value={driver.id}>{driver.name}</option>)}
                            </Form.Select>
                        </Form.Group>
                        <Form.Text>The order moves out for delivery when pickup is recorded.</Form.Text>
                    </>}
                    {error && <p role="alert" className="text-danger mt-3 mb-0">{error}</p>}
                </Modal.Body>
                <Modal.Footer>
                    <Button variant="secondary" onClick={onClose} disabled={busy}>Close</Button>
                    <Button type="submit" variant="success" disabled={busy || loading || disabled || !loaded || !driverId}>
                        {busy ? 'Saving...' : delivery ? 'Assign driver' : 'Create delivery'}
                    </Button>
                </Modal.Footer>
            </Form>
        </Modal>
    );
};

export default CreateDeliveryModal
