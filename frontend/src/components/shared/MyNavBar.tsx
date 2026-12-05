import { Button } from 'react-bootstrap';

import Container from 'react-bootstrap/Container';
import Nav from 'react-bootstrap/Nav';
import Navbar from 'react-bootstrap/Navbar';
import { FaShoppingCart } from 'react-icons/fa';
import { useNavigate, useOutletContext } from 'react-router-dom';
import { signOut } from '../../services/signOut';
import { CustomerRole } from '../../schemas/customerRole';

interface MyNavBarProps {
  customerName?: string;
}

const MyNavBar = (props: MyNavBarProps) => {
  const navigate = useNavigate();
  const user = useOutletContext<Customer>();
  const isManager = user.role === CustomerRole.OWNER || user.role === CustomerRole.ADMIN;

  return (
    <Navbar bg="dark" data-bs-theme="dark" sticky="top" className="py-3 shadow-lg">
        <Container>
          <Navbar.Brand className="fw-bold" style={{cursor: "pointer"}} onClick={() => navigate("/")}>OpenEats</Navbar.Brand>
          <Nav className="m-auto d-row gap-4">
            {isManager ? (
              <Nav.Link href="/" className="fs-7">My Restaurants</Nav.Link>
            ) : (
              <>
                <Nav.Link href="/" className="fs-7">Discover</Nav.Link>
                <Nav.Link href="/orders" className="fs-7">My Orders</Nav.Link>
              </>
            )}
            {user.role === CustomerRole.ADMIN && <Nav.Link href="/reports" className="fs-7">Reports</Nav.Link>}
            <Nav.Link href="/account" className="fs-7">Account</Nav.Link>
          </Nav>
          <div className="d-flex flex-row gap-4 text-body align-items-center fs-7">
            {!isManager && <Nav.Link href="/cart" className="d-flex gap-2 align-items-center"><FaShoppingCart /> Cart</Nav.Link>}
            <div className="text-body vr"></div>
            <span className="text-secondary-emphasis">{props.customerName ?? user.name}</span>
            <Button variant="outline-danger" className="fs-7" onClick={signOut}>Sign Out</Button>
          </div>         
        </Container>
      </Navbar>
  )
}

export default MyNavBar
