import Bot from '@lucide/svelte/icons/bot';
import Briefcase from '@lucide/svelte/icons/briefcase';
import ChartColumn from '@lucide/svelte/icons/chart-column';
import CircleHelp from '@lucide/svelte/icons/circle-help';
import FileText from '@lucide/svelte/icons/file-text';
import LayoutDashboard from '@lucide/svelte/icons/layout-dashboard';
import Search from '@lucide/svelte/icons/search';
import type { Component } from 'svelte';

export const invalidateKeys = {
	cvs: 'app:cvs',
	jds: 'app:jds',
	reports: 'app:reports',
	models: 'app:models'
} as const;

export const paths = {
	home: '/',
	cvs: '/cvs',
	cv: (id: string) => `/cvs/${id}`,
	jds: '/jds',
	jd: (id: string) => `/jds/${id}`,
	analyze: '/analyze',
	reports: '/reports',
	report: (id: string) => `/reports/${id}`,
	models: '/models',
	usage: '/usage'
} as const;

export type NavItem = {
	href: '/' | '/cvs' | '/jds' | '/reports' | '/models' | '/analyze' | '/usage';
	label: string;
	icon: Component;
};

export const navItems: NavItem[] = [
	{ href: paths.home, label: 'Dashboard', icon: LayoutDashboard },
	{ href: paths.analyze, label: 'New Analysis', icon: Search },
	{ href: paths.reports, label: 'Analysis Reports', icon: ChartColumn },
	{ href: paths.cvs, label: 'Manage CV / Resume', icon: FileText },
	{ href: paths.jds, label: 'Manage JD', icon: Briefcase },
	{ href: paths.models, label: 'Manage AI Models', icon: Bot },
	{ href: paths.usage, label: 'How to use', icon: CircleHelp }
];
