import { rethrowAsHttpError } from '#lib/api/load';
import { listProviderModels, listProviders } from '#lib/api/providers';
import { getReport, type Report } from '#lib/api/report';
import { invalidateKeys } from '#lib/nav';

export async function load({
	fetch,
	depends,
	params
}: {
	fetch: typeof globalThis.fetch;
	depends: (...deps: string[]) => void;
	params: { id?: string };
}) {
	depends(invalidateKeys.reports);
	const id = params.id;
	if (id === undefined || id.length === 0) {
		throw new Error('Missing report id');
	}
	try {
		const report = await getReport(id, fetch);
		const context = await providerContext(report, fetch);
		return { report, ...context };
	} catch (err) {
		return rethrowAsHttpError(err);
	}
}

async function providerContext(
	report: Report,
	fetch: typeof globalThis.fetch
): Promise<{ remote: boolean; providerLabel: string }> {
	try {
		const { providers } = await listProviders(fetch);
		const provider = providers.find((item) => item.id === report.provider);
		if (!provider) return { remote: false, providerLabel: report.provider };
		let modelRemote = false;
		try {
			const { models } = await listProviderModels(provider.id, fetch);
			modelRemote = models.find((model) => model.name === report.model)?.remote ?? false;
		} catch {
			modelRemote = false;
		}
		return { remote: modelRemote || provider.remote, providerLabel: provider.label };
	} catch {
		return { remote: false, providerLabel: report.provider };
	}
}
