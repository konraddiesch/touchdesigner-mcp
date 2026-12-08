import type { McpServer } from "@modelcontextprotocol/server";
import { describe, expect, it } from "vitest";
import { TOOL_NAMES } from "../../src/core/constants.js";
import type { ILogger } from "../../src/core/logger.js";
import { registerTools } from "../../src/features/tools/register.js";
import type { TdNode } from "../../src/gen/endpoints/TouchDesignerAPI.js";
import type { TouchDesignerClient } from "../../src/tdClient/index.js";

type ToolHandler = (params?: Record<string, unknown>) => Promise<{
	content?: Array<{ type: string; text?: string }>;
}>;

class MockMcpServer {
	public tools = new Map<string, ToolHandler>();

	registerTool(name: string, ...rest: unknown[]): void {
		const args = [...rest];
		const handler = args.pop();
		if (typeof handler === "function") {
			this.tools.set(name, handler as ToolHandler);
		}
	}

	getTool(name: string): ToolHandler {
		const tool = this.tools.get(name);
		if (!tool) throw new Error(`Tool ${name} not registered`);
		return tool;
	}
}

const logger: ILogger = { sendLog: () => {} };

/**
 * Drive GET_TD_NODE_PARAMETERS over a client that records the query it got.
 */
async function runTool(
	node: TdNode,
	params: Record<string, unknown> = {},
): Promise<{ text: string; received: Record<string, unknown> | undefined }> {
	let received: Record<string, unknown> | undefined;
	const client = {
		getAdditionalToolResultContents: () => null,
		getNodeDetail: async (query: Record<string, unknown>) => {
			received = query;
			return { data: node, success: true };
		},
	} as unknown as TouchDesignerClient;

	const server = new MockMcpServer();
	registerTools(server as unknown as McpServer, logger, client);

	const result = await server.getTool(TOOL_NAMES.GET_TD_NODE_PARAMETERS)({
		nodePath: node.path,
		responseFormat: "markdown",
		...params,
	});

	return {
		received,
		text: result.content?.find((c) => c.type === "text")?.text ?? "",
	};
}

const node: TdNode = {
	id: 42,
	name: "controls",
	opType: "baseCOMP",
	path: "/project1/controls",
	properties: {
		Scale: 2,
		Speed: 1.2,
		Ty: 0.2,
		tx: 0.5,
	},
};

const wired: TdNode = {
	...node,
	parameterModes: {
		Scale: {
			bindExpr: "",
			bindMaster: null,
			exportOP: "/project1/ctrl1",
			exportSource: "scale",
			expr: "",
			mode: "export",
		},
		Speed: {
			bindExpr: "",
			bindMaster: null,
			exportOP: null,
			exportSource: null,
			expr: "me.time.seconds",
			mode: "expression",
		},
		Ty: {
			bindExpr: "parent().par.Ty",
			bindMaster: "parent().par.Ty",
			exportOP: null,
			exportSource: null,
			expr: "",
			mode: "bind",
		},
		tx: {
			bindExpr: "",
			bindMaster: null,
			exportOP: null,
			exportSource: null,
			expr: "",
			mode: "constant",
		},
	},
};

describe("GET_TD_NODE_PARAMETERS parameter modes", () => {
	it("forwards includeParameterModes to the API", async () => {
		const { received } = await runTool(node, { includeParameterModes: true });

		expect(received).toMatchObject({
			includeParameterModes: true,
			nodePath: "/project1/controls",
		});
	});

	it("renders export, bind and expression wiring on the value line", async () => {
		const { text } = await runTool(wired, { includeParameterModes: true });

		expect(text).toContain("| Scale | 2 [export ← /project1/ctrl1] |");
		expect(text).toContain("| Ty | 0.2 [bind ← parent().par.Ty] |");
		expect(text).toContain("| Speed | 1.2 [expression] |");
	});

	it("leaves constant parameters plain", async () => {
		const { text } = await runTool(wired, { includeParameterModes: true });

		expect(text).toContain("| tx | 0.5 |");
		expect(text).not.toContain("| tx | 0.5 [");
	});

	it("leaves the summary unchanged when no map was requested", async () => {
		const { text } = await runTool(node);

		expect(text).toContain("| tx | 0.5 |");
		expect(text).not.toContain("[export");
		expect(text).not.toContain("[bind");
		expect(text).not.toContain("[expression");
	});

	it("truncates a long wiring target", async () => {
		const longPath = `/project1/${"x".repeat(80)}`;
		const { text } = await runTool(
			{
				...node,
				parameterModes: {
					Scale: {
						bindExpr: "",
						bindMaster: null,
						exportOP: longPath,
						exportSource: null,
						expr: "",
						mode: "export",
					},
				},
			},
			{ includeParameterModes: true },
		);

		expect(text).toContain(`[export ← ${longPath.substring(0, 50)}...]`);
		expect(text).not.toContain(longPath);
	});
});
