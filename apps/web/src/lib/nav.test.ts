import { describe, expect, it } from 'vitest';
import { invalidateKeys, navItems, paths } from './nav';

describe('nav', () => {
	it('builds detail paths and keeps the sidebar destinations', () => {
		expect(paths.cv('cv-1')).toBe('/cvs/cv-1');
		expect(paths.jd('jd-1')).toBe('/jds/jd-1');
		expect(paths.report('report-1')).toBe('/reports/report-1');
		expect(paths.home).toBe('/');
		expect(paths.usage).toBe('/usage');

		expect(navItems.map((item) => item.href)).toEqual([
			paths.home,
			paths.analyze,
			paths.reports,
			paths.cvs,
			paths.jds,
			paths.models,
			paths.usage
		]);
		expect(navItems.map((item) => item.label)).toEqual([
			'Dashboard',
			'New Analysis',
			'Analysis Reports',
			'Manage CV / Resume',
			'Manage JD',
			'Manage AI Models',
			'How to use'
		]);
		expect(new Set(Object.values(invalidateKeys)).size).toBe(Object.keys(invalidateKeys).length);
	});
});
