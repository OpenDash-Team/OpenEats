import { Navigate, Outlet } from 'react-router-dom'
import useCurrentUser from '../../hooks/useCurrentUser'

const RequireLogin = () => {
    const { status: loginStatus, user } = useCurrentUser();

    if (loginStatus === 'checking' || loginStatus === 'error') {
        return (
            <main data-bs-theme="dark" className="min-vh-100 bg-dark text-body d-flex align-items-center justify-content-center">
                {loginStatus === 'checking'
                    ? <p>Loading...</p>
                    : <p role="alert">Could not check your session. Please try again.</p>}
            </main>
        );
    }
    if (loginStatus === 'loggedOut') return <Navigate to="/login" replace />;

    return <Outlet context={user} />;
}

export default RequireLogin
