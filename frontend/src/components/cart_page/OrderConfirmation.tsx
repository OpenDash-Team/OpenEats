import { Card } from 'react-bootstrap'
import { Link } from 'react-router-dom'

interface OrderConfirmationProps {
    order: Order;
}

const OrderConfirmation = ({ order }: OrderConfirmationProps) => (
    <Card>
        <Card.Body>
            <Card.Title className="fs-6 fw-bold">Order placed</Card.Title>
            <Card.Text className="fs-7 text-secondary-emphasis">Order {order.id}</Card.Text>
            <div className="d-flex flex-column gap-1 mt-3">
                {order.items.map((item) => (
                    <div key={item.menuItemId} className="d-flex justify-content-between gap-3 fs-7">
                        <span>{item.quantity} × {item.name}</span>
                        <span>{item.lineTotal} {order.currency}</span>
                    </div>
                ))}
            </div>
            <div className="d-flex justify-content-between gap-3 fs-7 fw-bold mt-3">
                <span>Total</span>
                <span>{order.total} {order.currency}</span>
            </div>
            <div className="mt-3">
                <div className="fs-8 text-secondary-emphasis">Delivery address</div>
                <div className="fs-7">{order.deliveryAddress}</div>
            </div>
            <Link to="/" className="btn btn-outline-light btn-sm mt-4">
                Continue shopping
            </Link>
        </Card.Body>
    </Card>
)

export default OrderConfirmation
