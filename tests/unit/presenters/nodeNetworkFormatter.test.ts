import { describe, expect, it } from "vitest";
import {
	formatNodeNetwork,
	type NodeNetworkData,
} from "../../../src/features/tools/presenter/networkFormatter.js";
import type {
	TdNetwork,
	TdNetworkConnection,
} from "../../../src/gen/endpoints/TouchDesignerAPI.js";

function edge(
	sourcePath: string,
	sourceIndex: number,
	targetPath: string,
	targetIndex: number,
): TdNetworkConnection {
	return {
		source: { connectorIndex: sourceIndex, path: sourcePath },
		target: { connectorIndex: targetIndex, path: targetPath },
	};
}

function network(overrides: Partial<TdNetwork> = {}): NodeNetworkData {
	return {
		connections: [edge("/project1/sandbox/a", 0, "/project1/sandbox/b", 0)],
		externalConnections: [],
		nodes: [
			{ name: "a", opType: "noiseTOP", path: "/project1/sandbox/a" },
			{ name: "b", opType: "levelTOP", path: "/project1/sandbox/b" },
		],
		omittedConnections: 0,
		omittedNodes: 0,
		parentPath: "/project1/sandbox",
		truncated: false,
		warnings: [],
		...overrides,
	};
}

describe("nodeNetworkFormatter", () => {
	describe("formatNodeNetwork", () => {
		it("says so when there is no payload", () => {
			expect(formatNodeNetwork(undefined)).toBe(
				"No network information is available.",
			);
		});

		it("handles an empty COMP without inventing a node", () => {
			const text = formatNodeNetwork(network({ connections: [], nodes: [] }), {
				detailLevel: "minimal",
			});

			expect(text).toContain("0 node(s), 0 connection(s)");
			expect(text).toContain("No child nodes matched.");
		});

		it("formats minimal as a header and edge lines", () => {
			const text = formatNodeNetwork(network(), { detailLevel: "minimal" });

			expect(text).toContain("Network in /project1/sandbox: 2 node(s)");
			expect(text).toContain(
				"/project1/sandbox/a[out 0] -> /project1/sandbox/b[in 0]",
			);
			expect(text).not.toContain("noiseTOP (1)");
		});

		it("formats summary as nodes grouped by operator type", () => {
			const text = formatNodeNetwork(network(), { detailLevel: "summary" });

			expect(text).toContain("Nodes:");
			expect(text).toContain("noiseTOP (1)");
			expect(text).toContain("levelTOP (1)");
			expect(text).toContain("• a [/project1/sandbox/a]");
			expect(text).toContain("Connections (1):");
		});

		it("formats detailed as the structured payload", () => {
			const data = network();
			const text = formatNodeNetwork(data, {
				detailLevel: "detailed",
				responseFormat: "json",
			});

			const parsed = JSON.parse(text) as TdNetwork;
			expect(parsed.parentPath).toBe("/project1/sandbox");
			expect(parsed.nodes).toHaveLength(2);
			expect(parsed.connections).toHaveLength(1);
		});

		it("caps the display with limit without claiming the read was cut", () => {
			const text = formatNodeNetwork(
				network({
					nodes: [
						{ name: "a", opType: "noiseTOP", path: "/project1/sandbox/a" },
						{ name: "b", opType: "noiseTOP", path: "/project1/sandbox/b" },
						{ name: "c", opType: "noiseTOP", path: "/project1/sandbox/c" },
					],
				}),
				{ detailLevel: "summary", limit: 2 },
			);

			expect(text).toContain("1 more node(s) not shown");
			expect(text).not.toContain("matched but were not read");
			expect(text).toContain("Use detailLevel='detailed'");
		});

		it("honours includeHints for display cuts but keeps read notices", () => {
			const text = formatNodeNetwork(
				network({
					nodes: [
						{ name: "a", opType: "noiseTOP", path: "/project1/sandbox/a" },
						{ name: "b", opType: "noiseTOP", path: "/project1/sandbox/b" },
						{ name: "c", opType: "noiseTOP", path: "/project1/sandbox/c" },
					],
					omittedNodes: 4,
					truncated: true,
				}),
				{
					detailLevel: "minimal",
					includeHints: false,
					limit: 1,
				},
			);

			expect(text).not.toContain("not shown");
			expect(text).toContain("matched but were not read");
		});

		it("reports external connections separately when present", () => {
			const text = formatNodeNetwork(
				network({
					externalConnections: [
						edge("/project1/sandbox/b", 0, "/project1/elsewhere/c", 1),
					],
				}),
				{ detailLevel: "summary" },
			);

			expect(text).toContain("External connections (1):");
			expect(text).toContain(
				"/project1/sandbox/b[out 0] -> /project1/elsewhere/c[in 1]",
			);
		});

		it("reports both maxNodes and connection caps as read truncation", () => {
			const text = formatNodeNetwork(
				network({ omittedNodes: 4, truncated: true }),
				{ detailLevel: "minimal" },
			);

			expect(text).toContain("4 more node(s) matched but were not read");
			expect(text).toContain("maxNodes");

			const capped = formatNodeNetwork(network({ omittedConnections: 7 }), {
				detailLevel: "minimal",
			});

			expect(capped).toContain("7 connection(s) were omitted");
		});

		it("surfaces warnings even when no nodes matched", () => {
			const text = formatNodeNetwork(
				network({
					connections: [],
					nodes: [],
					warnings: ["Could not read outputConnectors of /a: boom"],
				}),
				{ detailLevel: "minimal" },
			);

			expect(text).toContain("Warnings:");
			expect(text).toContain("Could not read outputConnectors of /a: boom");
		});
	});
});
