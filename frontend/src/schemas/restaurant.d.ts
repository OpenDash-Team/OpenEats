interface Restaurant {
    type: "Restaurant";
    id: string;
    ownerId?: string | null;
    name: string;
    description: string;
    address: string;
    telephone: string;
    openingHours: string;
    isActive?: boolean;
    hasMenu: Menu | null;
}
