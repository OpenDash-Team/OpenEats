import { useEffect, useState } from 'react'
import { fetchCustomer } from '../api/fetchCustomer'

type UserSession =
    | { status: 'checking' | 'loggedOut' | 'error'; user: null }
    | { status: 'loggedIn'; user: Customer };

const useCurrentUser = (): UserSession => {
    const [session, setSession] = useState<UserSession>(() => ({
        status: localStorage.getItem('token') ? 'checking' : 'loggedOut',
        user: null,
    }));

    useEffect(() => {
        let active = true;
        const token = localStorage.getItem('token');
        const onSessionExpired = () => setSession({ status: 'loggedOut', user: null });
        const onStorage = (event: StorageEvent) => {
            if (event.key === 'token' && event.newValue !== token) onSessionExpired();
        };
        window.addEventListener('session-expired', onSessionExpired);
        window.addEventListener('storage', onStorage);

        if (token) {
            fetchCustomer().then((user) => {
                if (active && localStorage.getItem('token') === token) setSession({ status: 'loggedIn', user });
            }).catch(() => {
                if (active) setSession({ status: localStorage.getItem('token') === token ? 'error' : 'loggedOut', user: null });
            });
        }

        return () => {
            active = false;
            window.removeEventListener('session-expired', onSessionExpired);
            window.removeEventListener('storage', onStorage);
        };
    }, []);

    return session;
}

export default useCurrentUser
