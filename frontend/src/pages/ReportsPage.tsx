import { useEffect, useState } from 'react'
import { Button, Card, Container, Table } from 'react-bootstrap'
import { Navigate, useOutletContext } from 'react-router-dom'
import { request } from '../api/request'
import UserPageLayout from '../components/shared/UserPageLayout'
import { CustomerRole } from '../schemas/customerRole'

interface Revenue { restaurantId: string; restaurantName: string | null; currency: string; revenue: string }
interface TopItem { menuItemId: string; restaurantId: string; name: string; quantity: number }
interface StatusCount { status: string; count: number }

const AdminReports = () => {
    const [revenue, setRevenue] = useState<Revenue[]>([]);
    const [items, setItems] = useState<TopItem[]>([]);
    const [counts, setCounts] = useState<StatusCount[]>([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState('');
    const [refresh, setRefresh] = useState(0);

    useEffect(() => {
        let active = true;
        setLoading(true);
        setError('');
        Promise.all([
            request<Revenue[]>('/reports/revenue'),
            request<TopItem[]>('/reports/top-items'),
            request<StatusCount[]>('/reports/order-counts'),
        ]).then(([revenueData, itemData, countData]) => {
            if (!active) return;
            setRevenue(revenueData);
            setItems(itemData);
            setCounts(countData);
        }).catch((cause) => {
            if (active) setError(cause instanceof Error ? cause.message : 'Could not load reports.');
        }).finally(() => {
            if (active) setLoading(false);
        });
        return () => { active = false; };
    }, [refresh]);

    return (
        <UserPageLayout className="gap-4">
            <Container className="d-flex justify-content-between align-items-center">
                <div><h1 className="fs-4">Reports</h1><p className="text-secondary-emphasis mb-0">Order and revenue overview</p></div>
                <Button variant="outline-secondary" size="sm" disabled={loading} onClick={() => setRefresh((value) => value + 1)}>Refresh</Button>
            </Container>
            <Container className="d-flex flex-column gap-4">
                {loading && <p>Loading reports...</p>}
                {error && <p role="alert" className="text-danger">{error}</p>}
                {!loading && !error && <>
                    <Card><Card.Body><Card.Title>Revenue by restaurant</Card.Title><Card.Text className="fs-7 text-secondary-emphasis">Revenue from delivered orders.</Card.Text>
                        {revenue.length === 0 ? <p className="mb-0">No revenue yet.</p> : <Table responsive><thead><tr><th>Restaurant</th><th>Revenue</th></tr></thead><tbody>{revenue.map((row) => <tr key={`${row.restaurantId}-${row.currency}`}><td>{row.restaurantName ?? row.restaurantId}</td><td>{row.revenue} {row.currency}</td></tr>)}</tbody></Table>}
                    </Card.Body></Card>
                    <Card><Card.Body><Card.Title>Most-ordered items</Card.Title>
                        {items.length === 0 ? <p className="mb-0">No ordered items yet.</p> : <Table responsive><thead><tr><th>Item</th><th>Restaurant ID</th><th>Quantity</th></tr></thead><tbody>{items.map((row) => <tr key={`${row.restaurantId}-${row.menuItemId}`}><td>{row.name}</td><td>{row.restaurantId}</td><td>{row.quantity}</td></tr>)}</tbody></Table>}
                    </Card.Body></Card>
                    <Card><Card.Body><Card.Title>Orders by status</Card.Title>
                        {counts.length === 0 ? <p className="mb-0">No orders yet.</p> : <Table responsive><thead><tr><th>Status</th><th>Orders</th></tr></thead><tbody>{counts.map((row) => <tr key={row.status}><td className="text-capitalize">{row.status.replaceAll('_', ' ')}</td><td>{row.count}</td></tr>)}</tbody></Table>}
                    </Card.Body></Card>
                </>}
            </Container>
        </UserPageLayout>
    );
};

const ReportsPage = () => {
    const user = useOutletContext<Customer>();
    return user.role === CustomerRole.ADMIN ? <AdminReports /> : <Navigate to="/" replace />;
};

export default ReportsPage
