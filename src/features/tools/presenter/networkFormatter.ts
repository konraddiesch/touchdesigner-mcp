/**
 * Node Network Formatter
 *
 * Formats the read-only wiring of one COMP's direct children with
 * token-optimized output. Used by GET_TD_NETWORK.
 */

import type {
	TdNetwork,
	TdNetworkConnection,
	TdNetworkEndpoint,
	TdNetworkNode,
} from "../../../gen/endpoints/TouchDesignerAPI.js";
import {
	DEFAULT_PRESENTER_FORMAT,
	type PresenterFormat,
	presentStructuredData,
} from "./presenter.js";
import type { FormatterOptions } from "./responseFormatter.js";
import {
	describeTruncation,
	finalizeFormattedText,
	limitArray,
	mergeFormatterOptions,
} from "./responseFormatter.js";

export type NodeNetworkData = TdNetwork;

interface NetworkGroup {
	type: string;
	count: number;
	nodes: TdNetworkNode[];
}

/**
 * Format one COMP's network topology.
 *
 * `limit` caps what is displayed here; `maxNodes` caps what the server read
 * and is reported separately, from the payload's own truncation fields.
 */
export function formatNodeNetwork(
	data: NodeNetworkData | undefined,
	options?: FormatterOptions,
): string {
	const opts = mergeFormatterOptions(options);

	if (!data) {
		return "No network information is available.";
	}

	if (opts.detailLevel === "detailed") {
		return formatDetailed(data, opts.responseFormat);
	}

	const nodes = data.nodes ?? [];
	const connections = data.connections ?? [];
	const external = data.externalConnections ?? [];
	const warnings = data.warnings ?? [];

	const { items: shownNodes } = limitArray(nodes, opts.limit);
	const { items: shownConnections } = limitArray(connections, opts.limit);
	const { items: shownExternal } = limitArray(external, opts.limit);
	const omittedForDisplay = {
		connections: connections.length - shownConnections.length,
		external: external.length - shownExternal.length,
		nodes: nodes.length - shownNodes.length,
	};

	const groups = buildGroups(shownNodes);
	const lines: string[] = [
		`Network in ${data.parentPath}: ${nodes.length} node(s), ` +
			`${connections.length} connection(s)` +
			(external.length > 0 ? `, ${external.length} external` : "") +
			".",
	];

	if (nodes.length === 0) {
		lines.push("", "No child nodes matched.");
	} else if (opts.detailLevel === "summary") {
		lines.push("", "Nodes:", ...renderGroups(groups));
	}

	if (shownConnections.length > 0) {
		lines.push("", `Connections (${connections.length}):`);
		lines.push(...renderEdges(shownConnections));
	}

	if (external.length > 0) {
		lines.push("", `External connections (${external.length}):`);
		lines.push(...renderEdges(shownExternal));
	}

	// Read notices stay unconditional: they report what the server could not
	// read, which is a completeness caveat rather than a display preference.
	// The display notices below are the ones `includeHints` governs, as in
	// nodeListFormatter.
	const readNotices = buildReadNotices(data);
	if (readNotices.length > 0) {
		lines.push("", ...readNotices);
	}

	const displayNotices = opts.includeHints
		? buildDisplayNotices(omittedForDisplay, opts.limit)
		: [];
	if (displayNotices.length > 0) {
		lines.push("", ...displayNotices);
	}

	if (warnings.length > 0) {
		lines.push("", "Warnings:", ...warnings.map((warning) => `- ${warning}`));
	}

	const context = {
		connectionCount: connections.length,
		connections: shownConnections.map(renderEdge),
		displayLimit: opts.limit ?? null,
		externalConnectionCount: external.length,
		externalConnections: shownExternal.map(renderEdge),
		groups,
		nodeCount: nodes.length,
		omittedConnections: data.omittedConnections,
		omittedNodes: data.omittedNodes,
		parentPath: data.parentPath,
		readTruncated: data.truncated,
		warnings,
	};

	return finalizeFormattedText(lines.join("\n"), opts, {
		context: { title: `Network in ${data.parentPath}` },
		// `truncated` is left to finalizeFormattedText: it marks a payload
		// whose displayed collections were capped by `limit`, while
		// `readTruncated` is the server's maxNodes answer. One key cannot
		// carry both without one of them becoming wrong.
		structured: context,
		template: "default",
		truncation: describeTruncation(opts.limit, {
			connections: {
				returned: shownConnections.length,
				total: connections.length,
			},
			externalConnections: {
				returned: shownExternal.length,
				total: external.length,
			},
			nodes: { returned: shownNodes.length, total: nodes.length },
		}),
	});
}

function buildGroups(nodes: TdNetworkNode[]): NetworkGroup[] {
	const byType = new Map<string, TdNetworkNode[]>();
	for (const node of nodes) {
		const type = node.opType || "unknown";
		const group = byType.get(type);
		if (group) {
			group.push(node);
		} else {
			byType.set(type, [node]);
		}
	}
	return Array.from(byType.entries()).map(([type, typeNodes]) => ({
		count: typeNodes.length,
		nodes: typeNodes,
		type,
	}));
}

function renderGroups(groups: NetworkGroup[]): string[] {
	const lines: string[] = [];
	for (const group of groups) {
		lines.push(`${group.type} (${group.count})`);
		for (const node of group.nodes) {
			lines.push(`  • ${node.name} [${node.path}]`);
		}
	}
	return lines;
}

function renderEdges(connections: TdNetworkConnection[]): string[] {
	return connections.map(renderEdge);
}

function renderEdge(connection: TdNetworkConnection): string {
	return `${renderEndpoint(connection.source, "out")} -> ${renderEndpoint(
		connection.target,
		"in",
	)}`;
}

function renderEndpoint(
	endpoint: TdNetworkEndpoint,
	side: "in" | "out",
): string {
	return `${endpoint.path}[${side} ${endpoint.connectorIndex}]`;
}

/**
 * Notices about what the server left unread, as opposed to what `limit`
 * removed from this view. Both are losses, but only the second is something
 * raising `limit` can recover.
 */
function buildReadNotices(data: NodeNetworkData): string[] {
	const notices: string[] = [];
	if (data.truncated || data.omittedNodes > 0) {
		notices.push(
			`💡 ${data.omittedNodes} more node(s) matched but were not read ` +
				"(maxNodes cap). Raise maxNodes to include them.",
		);
	}
	if (data.omittedConnections > 0) {
		notices.push(
			`💡 ${data.omittedConnections} connection(s) were omitted by the ` +
				"connection cap.",
		);
	}
	return notices;
}

function buildDisplayNotices(
	omitted: { connections: number; external: number; nodes: number },
	limit: number | undefined,
): string[] {
	if (limit === undefined) {
		return [];
	}
	const notices: string[] = [];
	if (omitted.nodes > 0) {
		notices.push(
			`💡 ${omitted.nodes} more node(s) not shown (limit=${limit}). ` +
				"Use detailLevel='detailed' or raise limit.",
		);
	}
	if (omitted.connections > 0) {
		notices.push(
			`💡 ${omitted.connections} more connection(s) not shown ` +
				`(limit=${limit}). Use detailLevel='detailed' or raise limit.`,
		);
	}
	if (omitted.external > 0) {
		notices.push(
			`💡 ${omitted.external} more external connection(s) not shown ` +
				`(limit=${limit}). Use detailLevel='detailed' or raise limit.`,
		);
	}
	return notices;
}

function formatDetailed(
	data: NodeNetworkData,
	format: PresenterFormat | undefined,
): string {
	const title = `Network in ${data.parentPath}`;
	const payloadFormat = format ?? DEFAULT_PRESENTER_FORMAT;
	return presentStructuredData(
		{
			context: {
				payloadFormat,
				title,
			},
			detailLevel: "detailed",
			structured: data,
			template: "detailedPayload",
			text: title,
		},
		payloadFormat,
	);
}
