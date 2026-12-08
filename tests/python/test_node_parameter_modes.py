"""Opt-in parameter wiring metadata for ``get_node_detail``.

``_get_node_properties`` only reports ``par.eval()`` values, so a constant and
a bound parameter look identical. ``include_parameter_modes=True`` adds a
``parameterModes`` map keyed by parameter name; without the flag the payload
must stay exactly as it was, because every existing caller depends on it.
"""

from conftest import FakeOp, FakePar, FakeParMode
import pytest

from mcp.services.api_service import TouchDesignerApiService

NODE = "/project1/controls"


@pytest.fixture
def service():
	return TouchDesignerApiService()


def data(result):
	"""The payload of a successful call."""

	assert result["success"] is True, result
	return result["data"]


class TestOptIn:
	def test_default_omits_parameter_modes_and_keeps_values(self, service, scene):
		node = scene(NODE)
		node.add_par(FakePar("tx", value=0.5))

		payload = data(service.get_node_detail(NODE))

		assert "parameterModes" not in payload
		assert payload["properties"] == {"tx": 0.5}

	def test_false_behaves_like_the_default(self, service, scene):
		node = scene(NODE)
		node.add_par(FakePar("tx", value=0.5))

		payload = data(service.get_node_detail(NODE, include_parameter_modes=False))

		assert "parameterModes" not in payload

	def test_query_string_flags_are_coerced(self, service, scene):
		# The WebServerDAT hands the flag over as a string, and "false" is
		# truthy in Python; _coerce_bool exists for exactly this shape.
		node = scene(NODE)
		node.add_par(FakePar("tx", value=0.5))

		without = data(service.get_node_detail(NODE, include_parameter_modes="false"))
		with_modes = data(service.get_node_detail(NODE, include_parameter_modes="true"))

		assert "parameterModes" not in without
		assert "parameterModes" in with_modes

	def test_flag_lists_constant_parameters_too(self, service, scene):
		node = scene(NODE)
		node.add_par(FakePar("tx", value=0.5))
		node.add_par(FakePar("Speed", value=1.2, mode=FakeParMode.EXPRESSION))

		payload = data(service.get_node_detail(NODE, include_parameter_modes=True))

		assert set(payload["parameterModes"]) == {"tx", "Speed"}
		assert payload["parameterModes"]["tx"]["mode"] == "constant"
		assert payload["parameterModes"]["Speed"]["mode"] == "expression"


class TestModesAndWiring:
	def test_expression_mode_carries_its_expression(self, service, scene):
		node = scene(NODE)
		node.add_par(
			FakePar(
				"Speed",
				mode=FakeParMode.EXPRESSION,
				expr="me.time.seconds",
			)
		)

		entry = data(service.get_node_detail(NODE, include_parameter_modes=True))[
			"parameterModes"
		]["Speed"]

		assert entry == {
			"mode": "expression",
			"expr": "me.time.seconds",
			"bindExpr": "",
			"bindMaster": None,
			"exportOP": None,
			"exportSource": None,
		}

	def test_bind_mode_carries_master_and_expression(self, service, scene):
		node = scene(NODE)
		node.add_par(
			FakePar(
				"Ty",
				mode=FakeParMode.BIND,
				bindMaster=FakeOp("/project1/ctrl1"),
				bindExpr="parent().par.Ty",
			)
		)

		entry = data(service.get_node_detail(NODE, include_parameter_modes=True))[
			"parameterModes"
		]["Ty"]

		assert entry["mode"] == "bind"
		assert entry["bindMaster"] == "/project1/ctrl1"
		assert entry["bindExpr"] == "parent().par.Ty"

	def test_export_mode_carries_operator_and_source(self, service, scene):
		node = scene(NODE)
		node.add_par(
			FakePar(
				"tx",
				mode=FakeParMode.EXPORT,
				exportOP=FakeOp("/project1/ctrl1"),
				exportSource="tx",
			)
		)

		entry = data(service.get_node_detail(NODE, include_parameter_modes=True))[
			"parameterModes"
		]["tx"]

		assert entry["mode"] == "export"
		assert entry["exportOP"] == "/project1/ctrl1"
		assert entry["exportSource"] == "tx"

	def test_a_mode_without_td_par_mode_falls_back_to_its_string(self, service, scene):
		node = scene(NODE)
		node.add_par(FakePar("tx", mode="ParMode.EXPORT"))

		entry = data(service.get_node_detail(NODE, include_parameter_modes=True))[
			"parameterModes"
		]["tx"]

		assert entry["mode"] == "export"


class TestUnreadableWiring:
	def test_an_object_without_a_path_is_read_as_its_string(self, service, scene):
		class PathlessMaster:
			def __str__(self):
				return "parent().par.Ty"

		node = scene(NODE)
		node.add_par(
			FakePar(
				"Ty",
				mode=FakeParMode.BIND,
				bindMaster=PathlessMaster(),
			)
		)
		node.add_par(
			FakePar(
				"tz",
				mode=FakeParMode.EXPORT,
				exportOP=PathlessMaster(),
			)
		)

		modes = data(service.get_node_detail(NODE, include_parameter_modes=True))[
			"parameterModes"
		]

		assert modes["Ty"]["bindMaster"] == "parent().par.Ty"
		assert modes["tz"]["exportOP"] == "parent().par.Ty"

	def test_a_target_that_cannot_be_resolved_keeps_the_entry(self, service, scene):
		class StaleMaster:
			@property
			def path(self):
				raise RuntimeError("stale operator")

		node = scene(NODE)
		node.add_par(
			FakePar(
				"Ty",
				mode=FakeParMode.BIND,
				bindMaster=StaleMaster(),
				bindExpr="parent().par.Ty",
			)
		)

		entry = data(service.get_node_detail(NODE, include_parameter_modes=True))[
			"parameterModes"
		]["Ty"]

		assert entry["mode"] == "bind"
		assert entry["bindMaster"] is None
		assert entry["bindExpr"] == "parent().par.Ty"

	def test_one_unreadable_attribute_keeps_the_rest_of_the_entry(self, service, scene):
		node = scene(NODE)
		node.add_par(
			FakePar(
				"tx",
				mode=FakeParMode.EXPRESSION,
				expr=RuntimeError("expr unavailable"),
			)
		)

		entry = data(service.get_node_detail(NODE, include_parameter_modes=True))[
			"parameterModes"
		]["tx"]

		assert entry["mode"] == "expression"
		assert entry["expr"] == ""
		assert entry["exportOP"] is None

	def test_an_unrecognized_mode_is_skipped(self, service, scene):
		# The payload's mode must stay inside the schema enum; an unknown
		# spelling is unreadable wiring, not a fifth mode.
		node = scene(NODE)
		node.add_par(FakePar("weird", mode="ParMode.UNKNOWN"))
		node.add_par(FakePar("tx", value=1))

		modes = data(service.get_node_detail(NODE, include_parameter_modes=True))[
			"parameterModes"
		]

		assert set(modes) == {"tx"}

	def test_a_parameter_whose_mode_cannot_be_read_is_skipped(self, service, scene):
		node = scene(NODE)
		node.add_par(FakePar("broken", mode=RuntimeError("mode unavailable")))
		node.add_par(FakePar("tx", value=1))

		modes = data(service.get_node_detail(NODE, include_parameter_modes=True))[
			"parameterModes"
		]

		assert set(modes) == {"tx"}
