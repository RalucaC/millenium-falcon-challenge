import { Routes } from '@angular/router';

export const routes: Routes = [
    {
        path: '', 
        redirectTo: 'crisis-list', 
        pathMatch: 'full'
    },
    {
        path: 'crisis-list', 
        loadComponent: () => import('./crisis-list/crisis-list').then((x) => x.CrisisListComponent),
    },
    {
        path: 'heroes-list', 
        loadComponent: () => import('./heroes-list/heroes-list').then((x) => x.HeroesListComponent),
    },
];
