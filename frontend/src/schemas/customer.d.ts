interface Customer {
    id: string;
    name: string;
    email: string;
    telephone: string | null;
    address: string | null;
    role: import('./customerRole').CustomerRole;
    isActive: boolean;
}
