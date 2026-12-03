"""Read-only network topology for one COMP's direct children.

``get_node_network`` answers "how is this level wired?" without a
project-wide scan: nodes are the direct children of ``parentPath`` and
connections are the regular operator wires between them. Internal and
external wires are kept apart, edges to siblings that the pattern or
``maxNodes`` left out are neither, and read failures are reported per node or
per connector instead of failing the call.
"""

import pytest

from mcp.services.api_service import TouchDesignerApiService

PARENT = "/project1/network"
A = f"{PARENT}/a"
B = f"{PARENT}/b"
C = f"{PARENT}/c"
OUTSIDE = "/project1/elsewhere"
D = f"{OUTSIDE}/d"


@pytest.fixture
def service():
	return TouchDesignerApiService()


def data(result):
	"""The payload of a successful call."""

	assert result["success"] is True, result
	return result["data"]


def node_paths(payload):
	return [node["path"] for node in payload["nodes"]]


def edges(connections):
	"""Connections flattened to (source, out, target, in) tuples."""

	return [
		(
			connection["source"]["path"],
			connection["source"]["connectorIndex"],
			connection["target"]["path"],
			connection["target"]["connectorIndex"],
		)
		for connection in connections
	]


class TestWiringShapes:
	def test_simple_chain(self, service, scene, td_stub):
		scene(PARENT, ops=(A, B))
		td_stub.ops[A].outputConnectors[0].connect(td_stub.ops[B])

		payload = data(service.get_node_network(PARENT))

		assert node_paths(payload) == [A, B]
		assert edges(payload["connections"]) == [(A, 0, B, 0)]
		assert payload["externalConnections"] == []
		assert payload["truncated"] is False
		assert payload["omittedNodes"] == 0
		assert payload["omittedConnections"] == 0
		assert payload["warnings"] == []

	def test_multi_input_composite_keeps_target_indices(self, service, scene, td_stub):
		# A composite (e.g. a geometryCOMP's two inputs) must report which
		# input each wire landed on, not just that the nodes touch.
		scene(PARENT, ops=(A, B), inputs=2)
		td_stub.ops[A].outputConnectors[0].connect(td_stub.ops[B].inputConnectors[0])
		td_stub.ops[A].outputConnectors[0].connect(td_stub.ops[B].inputConnectors[1])

		payload = data(service.get_node_network(PARENT))

		assert edges(payload["connections"]) == [(A, 0, B, 0), (A, 0, B, 1)]

	def test_fan_out(self, service, scene, td_stub):
		scene(PARENT, ops=(A, B, C))
		td_stub.ops[A].outputConnectors[0].connect(td_stub.ops[B])
		td_stub.ops[A].outputConnectors[0].connect(td_stub.ops[C])

		payload = data(service.get_node_network(PARENT))

		assert edges(payload["connections"]) == [(A, 0, B, 0), (A, 0, C, 0)]

	def test_isolated_node_has_no_connections(self, service, scene):
		scene(PARENT, ops=(A,))

		payload = data(service.get_node_network(PARENT))

		assert node_paths(payload) == [A]
		assert payload["connections"] == []
		assert payload["externalConnections"] == []
		assert payload["warnings"] == []

	def test_empty_comp_is_a_successful_empty_network(self, service, scene):
		scene(PARENT)

		payload = data(service.get_node_network(PARENT))

		assert payload["nodes"] == []
		assert payload["connections"] == []
		assert payload["truncated"] is False


class TestExternalConnections:
	def test_external_edges_are_opt_in(self, service, scene, td_stub):
		scene(PARENT, ops=(A, D))
		td_stub.ops[A].outputConnectors[0].connect(td_stub.ops[D])
		td_stub.ops[D].outputConnectors[0].connect(td_stub.ops[A])

		without = data(service.get_node_network(PARENT))

		assert without["connections"] == []
		assert without["externalConnections"] == []

	def test_outgoing_and_incoming_external_edges(self, service, scene, td_stub):
		scene(PARENT, ops=(A, B, D))
		td_stub.ops[A].outputConnectors[0].connect(td_stub.ops[B])
		td_stub.ops[A].outputConnectors[0].connect(td_stub.ops[D])
		td_stub.ops[D].outputConnectors[0].connect(td_stub.ops[A])

		payload = data(service.get_node_network(PARENT, include_external=True))

		# Sorted by source path: "/project1/elsewhere/d" precedes
		# "/project1/network/a".
		assert edges(payload["externalConnections"]) == [
			(D, 0, A, 0),
			(A, 0, D, 0),
		]
		# The internal A -> B wire is seen from both sides while external
		# collection is on; it must be listed exactly once.
		assert edges(payload["connections"]) == [(A, 0, B, 0)]

	def test_an_edge_to_an_unlisted_sibling_is_omitted_not_external(
		self, service, scene, td_stub
	):
		# B is a direct child, just excluded by the pattern. Calling that
		# "external" would claim the wire leaves the COMP when it does not.
		scene(PARENT, ops=(A, B))
		td_stub.ops[A].outputConnectors[0].connect(td_stub.ops[B])

		payload = data(
			service.get_node_network(PARENT, pattern="a*", include_external=True)
		)

		assert node_paths(payload) == [A]
		assert payload["connections"] == []
		assert payload["externalConnections"] == []

	def test_an_edge_beyond_max_nodes_is_omitted_not_external(
		self, service, scene, td_stub
	):
		# Same rule for the cap: B is a direct child that simply was not
		# read. The maxNodes cut does not move it outside the COMP.
		scene(PARENT, ops=(A, B))
		td_stub.ops[A].outputConnectors[0].connect(td_stub.ops[B])

		payload = data(
			service.get_node_network(PARENT, include_external=True, max_nodes=1)
		)

		assert node_paths(payload) == [A]
		assert payload["connections"] == []
		assert payload["externalConnections"] == []


class TestFilteringAndCaps:
	def test_pattern_filters_children_by_name(self, service, scene):
		scene(PARENT, ops=(A, B, f"{PARENT}/kick"))

		payload = data(service.get_node_network(PARENT, pattern="k*"))

		assert node_paths(payload) == [f"{PARENT}/kick"]

	def test_max_nodes_caps_after_the_path_sort(self, service, scene):
		scene(PARENT, ops=(C, A, B))

		payload = data(service.get_node_network(PARENT, max_nodes=2))

		assert node_paths(payload) == [A, B]
		assert payload["truncated"] is True
		assert payload["omittedNodes"] == 1

	def test_no_truncation_when_every_match_fits(self, service, scene):
		scene(PARENT, ops=(A, B))

		payload = data(service.get_node_network(PARENT, max_nodes=2))

		assert payload["truncated"] is False
		assert payload["omittedNodes"] == 0

	def test_internal_connections_are_capped(self, service, scene, td_stub):
		scene(PARENT, ops=(A, B))
		target = td_stub.ops[B].inputConnectors[0]
		td_stub.ops[A].outputConnectors[0].connections = [target] * 5001

		payload = data(service.get_node_network(PARENT))

		assert len(payload["connections"]) == 5000
		assert payload["omittedConnections"] == 1

	def test_connection_cap_is_shared_with_external_edges(
		self, service, scene, td_stub
	):
		# Internal wires are kept first; external wires take the remainder
		# of the same cap and the dropped ones are still counted.
		scene(PARENT, ops=(A, B, D))
		internal = td_stub.ops[B].inputConnectors[0]
		external = td_stub.ops[D].inputConnectors[0]
		td_stub.ops[A].outputConnectors[0].connections = [internal] * 4999 + [
			external,
			external,
		]

		payload = data(service.get_node_network(PARENT, include_external=True))

		assert len(payload["connections"]) == 4999
		assert len(payload["externalConnections"]) == 1
		assert payload["omittedConnections"] == 1

	def test_query_string_values_are_coerced(self, service, scene, td_stub):
		# TouchDesigner's WebServerDAT hands query parameters over as
		# strings, so the service must not compare "1" with an integer or
		# read "false" as truthy.
		scene(PARENT, ops=(A, B, D))
		td_stub.ops[A].outputConnectors[0].connect(td_stub.ops[D])

		payload = data(
			service.get_node_network(
				PARENT,
				include_external="false",
				max_nodes="1",
			)
		)

		assert node_paths(payload) == [A]
		assert payload["truncated"] is True
		assert payload["externalConnections"] == []


class TestRefusals:
	def test_missing_parent(self, service, scene):
		scene(PARENT)

		result = service.get_node_network("/project1/missing")

		assert result["success"] is False, result
		assert result["error"] == ("Parent node not found at path: /project1/missing")

	def test_non_comp_parent(self, service, scene):
		scene(PARENT, op_type="constantTOP")

		result = service.get_node_network(PARENT)

		assert result["success"] is False, result
		assert result["error"] == (
			f"Parent node is not a COMP and has no children: {PARENT}"
		)


class TestFailuresAreWarnings:
	def test_broken_connector_is_reported_and_skipped(self, service, scene, td_stub):
		scene(PARENT, ops=(A, B))

		class BrokenConnections:
			def __iter__(self):
				raise RuntimeError("connector read failed")

		td_stub.ops[A].outputConnectors[0].connections = BrokenConnections()

		payload = data(service.get_node_network(PARENT))

		assert node_paths(payload) == [A, B]
		assert payload["connections"] == []
		assert any(
			A in warning and "connector read failed" in warning
			for warning in payload["warnings"]
		)

	def test_connection_with_an_unresolvable_owner_is_skipped(
		self, service, scene, td_stub
	):
		scene(PARENT, ops=(A, B))

		class DanglingConnection:
			owner = None
			index = 0

		class InvalidOwner:
			path = B
			valid = False

		class InvalidOwnerConnection:
			owner = InvalidOwner()
			index = 0

		td_stub.ops[A].outputConnectors[0].connections = [
			DanglingConnection(),
			InvalidOwnerConnection(),
		]

		payload = data(service.get_node_network(PARENT))

		assert payload["connections"] == []
		assert payload["externalConnections"] == []
		assert any(A in warning for warning in payload["warnings"])

	def test_a_connector_whose_owner_cannot_be_read_is_skipped(
		self, service, scene, td_stub
	):
		scene(PARENT, ops=(A,))

		class ExplodingConnection:
			index = 0

			@property
			def owner(self):
				raise RuntimeError("owner read failed")

		td_stub.ops[A].outputConnectors[0].connections = [ExplodingConnection()]

		payload = data(service.get_node_network(PARENT))

		assert payload["connections"] == []
		assert payload["externalConnections"] == []
		assert any(
			A in warning and "owner read failed" in warning
			for warning in payload["warnings"]
		)


class TestDeterministicOrdering:
	def test_nodes_and_connections_ignore_engine_order(self, service, scene, td_stub):
		scene(PARENT, ops=(C, A, B))
		parent = td_stub.ops[PARENT]
		original_find_children = parent.findChildren

		def reversed_find_children(name=None, depth=None):
			return list(reversed(original_find_children(name=name, depth=depth)))

		parent.findChildren = reversed_find_children
		td_stub.ops[A].outputConnectors[0].connect(td_stub.ops[C])
		td_stub.ops[A].outputConnectors[0].connect(td_stub.ops[B])

		payload = data(service.get_node_network(PARENT))

		assert node_paths(payload) == [A, B, C]
		assert edges(payload["connections"]) == [
			(A, 0, B, 0),
			(A, 0, C, 0),
		]
