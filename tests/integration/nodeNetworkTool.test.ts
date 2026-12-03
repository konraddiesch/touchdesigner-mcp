import type { McpServer } from "@modelcontextprotocol/server";
import { describe, expect, it } from "vitest";
import { TOOL_NAMES } from "../../src/core/constants.js";
import type { ILogger } from "../../src/core/logger.js";
import { registerTools } from "../../src/features/tools/register.js";
import type { TdNetwork } from "../../src/gen/endpoints/TouchDesignerAPI.js";
import type { TouchDesignerClient } from "../../src/tdClient/index.js";

type ToolHandler = (params?: Record<string, unknown>) => Promise<{
	content?: Array<{ type: string; text?: string }>;
}>;

class MockMcpServer {
	public tools = new Map<string, ToolHandler>();
	public configs = new Map<string, { description?: string }>();

	registerTool(name: string, ...rest: unknown[]): void {
		const args = [...rest];
		const handler = args.pop();
		if (typeof handler === "function") {
			this.tools.set(name, handler as ToolHandler);
		}
		const config = args[0];
		if (config && typeof config === "object") {
			this.configs.set(name, config as { description?: string });
		}
	}

	getTool(name: string): ToolHandler {
		const tool = this.tools.get(name);
		if (!tool) throw new Error(`Tool ${name} not registered`);
		return tool;
	}

	getDescription(name: string): string {
		const config = this.configs.get(name);
		if (!config) throw new Error(`Tool ${name} not registered`);
		return config.description ?? "";
	}
}

const logger: ILogger = { sendLog: () => {} };

/**
 * Drive GET_TD_NETWORK end to end over a client that returns `network`.
 */
async function runTool(
	network: TdNetwork,
	params: Record<string, unknown> = {},
): Promise<string> {
	const client = {
		getAdditionalToolResultContents: () => null,
		getNodeNetwork: async (_params: unknown) => ({
			data: network,
			success: true,
		}),
	} as unknown as TouchDesignerClient;

	const server = new MockMcpServer();
	registerTools(server as unknown as McpServer, logger, client);

	const result = await server.getTool(TOOL_NAMES.GET_TD_NETWORK)({
		parentPath: network.parentPath,
		responseFormat: "markdown",
		...params,
	});

	return result.content?.find((c) => c.type === "text")?.text ?? "";
}

const chain: TdNetwork = {
	connections: [
		{
			source: { connectorIndex: 0, path: "/project1/sandbox/a" },
			target: { connectorIndex: 0, path: "/project1/sandbox/b" },
		},
	],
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
};

describe("GET_TD_NETWORK", () => {
	it("renders a wire as an output-to-input edge", async () => {
		const text = await runTool(chain, { detailLevel: "minimal" });

		expect(text).toContain(
			"/project1/sandbox/a[out 0] -> /project1/sandbox/b[in 0]",
		);
		expect(text).toContain("2 node(s), 1 connection(s)");
	});

	it("groups nodes by operator type at summary detail", async () => {
		const text = await runTool(chain);

		expect(text).toContain("noiseTOP (1)");
		expect(text).toContain("levelTOP (1)");
	});

	it("reports a maxNodes truncation as unread, not as missing display items", async () => {
		const truncated = await runTool(
			{ ...chain, omittedNodes: 5, truncated: true },
			{ detailLevel: "minimal" },
		);

		expect(truncated).toContain("5 more node(s) matched but were not read");
		expect(truncated).toContain("maxNodes");
	});

	it("forwards the read caps to the API", async () => {
		let received: Record<string, unknown> | undefined;
		const client = {
			getAdditionalToolResultContents: () => null,
			getNodeNetwork: async (params: unknown) => {
				received = params as Record<string, unknown>;
				return { data: chain, success: true };
			},
		} as unknown as TouchDesignerClient;
		const server = new MockMcpServer();
		registerTools(server as unknown as McpServer, logger, client);

		await server.getTool(TOOL_NAMES.GET_TD_NETWORK)({
			includeExternal: true,
			maxNodes: 50,
			parentPath: chain.parentPath,
		});

		// Formatting options are stripped; the read controls are not.
		expect(received).toMatchObject({
			includeExternal: true,
			maxNodes: 50,
			parentPath: chain.parentPath,
		});
		expect(received).not.toHaveProperty("detailLevel");
	});

	it("lists external wires only when the payload carries them", async () => {
		const external = {
			...chain,
			externalConnections: [
				{
					source: { connectorIndex: 0, path: "/project1/sandbox/b" },
					target: { connectorIndex: 1, path: "/project1/elsewhere/c" },
				},
			],
		};

		const without = await runTool(chain);
		const withExternal = await runTool(external);

		expect(without).not.toContain("External connections");
		expect(withExternal).toContain("External connections (1):");
		expect(withExternal).toContain(
			"/project1/sandbox/b[out 0] -> /project1/elsewhere/c[in 1]",
		);
	});

	it("surfaces read warnings without dropping the rest of the network", async () => {
		const text = await runTool({
			...chain,
			warnings: [
				"Could not read outputConnectors of /project1/sandbox/a: boom",
			],
		});

		expect(text).toContain("Warnings:");
		expect(text).toContain(
			"Could not read outputConnectors of /project1/sandbox/a: boom",
		);
		expect(text).toContain("/project1/sandbox/a[out 0]");
	});
});

/**
 * The contract the model reads. Read-only scope is the safety property: a
 * model must not reach for execute_python_script to inspect wiring, and must
 * not read this tool as a project-wide scan.
 */
describe("GET_TD_NETWORK contract", () => {
	it("states read-only, one level, maxNodes and the execute_python_script intent", () => {
		const client = {
			getAdditionalToolResultContents: () => null,
		} as unknown as TouchDesignerClient;
		const server = new MockMcpServer();
		registerTools(server as unknown as McpServer, logger, client);

		const description = server.getDescription(TOOL_NAMES.GET_TD_NETWORK);

		expect(description).toContain("Read-only");
		expect(description).toContain("one level deep");
		expect(description).toContain("never a project-wide scan");
		expect(description).toContain("maxNodes caps");
		expect(description).toContain("instead of execute_python_script");
	});
});
