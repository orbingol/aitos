import { describe, expect, it } from 'vitest';
import { appVersion } from './version';

describe('appVersion', () => {
	it('exposes a non-empty VITE_APP_VERSION string', () => {
		expect(typeof appVersion).toBe('string');
		expect(appVersion.length).toBeGreaterThan(0);
	});
});
