import { Routes } from '@angular/router';

export const routes: Routes = [
    {
        path: '',
        loadComponent: () => import('./odds/odds-page').then((x) => x.OddsPageComponent),
    },
];
