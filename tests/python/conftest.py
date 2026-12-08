"""Import td/modules with a stubbed ``td`` so TD-side logic can be tested off-TD.

``api_service`` reaches TouchDesigner only through ``import td``; nothing else
in its import graph touches TD at module scope. A stub module is therefore the
whole harness, in the same spirit as ``mcp/services/node_layout.py``, which
avoids ``import td`` outright so its geometry can be verified here.
"""

import fnmatch
from pathlib import Path
import sys
import types

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "td" / "modules"))


class FakeConnector:
	"""One side of a wire, mirroring the slice of ``Connector`` TD exposes.

	``connections`` holds the connectors on the opposite side; each carries
	its own ``owner`` and ``index``, which is what a walker reads back as the
	far end. Walking a node's ``outputConnectors`` therefore yields the
	target input connectors, and walking ``inputConnectors`` yields the source
	output ones.
	"""

	def __init__(self, owner, index: int, is_input: bool):
		self.owner = owner
		self.index = index
		self.isInput = is_input
		self.isOutput = not is_input
		self.connections = []

	def connect(self, other):
		"""Wire this connector to ``other``, an OP or a connector.

		Accepts both TouchDesigner spellings: from the output side
		``out.connect(op)``, and from the input side ``in.connect(op)``. Both
		sides record the wire so either can be walked.
		"""

		if self.isOutput:
			target = (
				other.inputConnectors[0] if hasattr(other, "inputConnectors") else other
			)
			self.connections.append(target)
			target.connections.append(self)
		else:
			source = (
				other.outputConnectors[0]
				if hasattr(other, "outputConnectors")
				else other
			)
			source.connections.append(self)
			self.connections.append(source)
		return self


class FakePar:
	"""The slice of Par the parameter-mode reader touches.

	Values live in a dict and are served through ``__getattr__`` so a test can
	make exactly one attribute raise. That is how a TouchDesigner build that
	cannot read ``par.mode`` or ``par.exportOP`` behaves, and it is the case
	the reader must survive without losing the other attributes.
	"""

	_DEFAULTS = {
		"mode": "constant",
		"expr": "",
		"bindExpr": "",
		"bindMaster": None,
		"exportOP": None,
		"exportSource": None,
	}

	def __init__(self, name: str, value=None, **attributes):
		self._attributes = dict(self._DEFAULTS)
		self._attributes.update(attributes)
		self._value = 0 if value is None else value
		self.name = name

	def __getattr__(self, name):
		if name in self._attributes:
			value = self._attributes[name]
			if isinstance(value, Exception):
				raise value
			return value
		raise AttributeError(name)

	def eval(self):
		return self._value


class FakeParModeMember:
	"""One member of the ``td.ParMode`` enum, as the reader compares against it."""

	def __init__(self, name: str):
		self.name = name

	def __str__(self):
		return f"ParMode.{self.name}"


class FakeParMode:
	"""Stands in for ``td.ParMode``; the four members a parameter can have."""

	CONSTANT = FakeParModeMember("CONSTANT")
	EXPRESSION = FakeParModeMember("EXPRESSION")
	EXPORT = FakeParModeMember("EXPORT")
	BIND = FakeParModeMember("BIND")


class FakeOp:
	"""The slice of OP the error parser, network reader and parameter reader touch.

	``errors``/``warnings`` are absent unless a test asks for them, which is
	how an older TouchDesigner build without ``OP.warnings`` behaves.
	"""

	_next_id = 0

	def __init__(
		self,
		path: str,
		op_type: str = "constantTOP",
		inputs: int = 1,
		outputs: int = 1,
		pars=(),
	):
		self.path = path
		self.name = path.rsplit("/", 1)[-1] or "root"
		self.OPType = op_type
		self.valid = True
		FakeOp._next_id += 1
		self.id = FakeOp._next_id
		self.inputConnectors = [
			FakeConnector(self, index, is_input=True) for index in range(inputs)
		]
		self.outputConnectors = [
			FakeConnector(self, index, is_input=False) for index in range(outputs)
		]
		# A COMP is the only operator that can have children, and TouchDesigner
		# marks it in the type name — every COMP family ends in "COMP"
		# (baseCOMP, geometryCOMP, containerCOMP). `get_nodes` guards on this
		# before calling findChildren, so the stub has to answer it honestly or
		# the guard is untestable.
		self.isCOMP = op_type.upper().endswith("COMP")
		# TouchDesigner only writes a prefixed line for an operator that has
		# something to say, so an operator a test puts in a scene has a
		# message of its own by default — on the errors stream only, since an
		# operator loud on both is the shape that hides a gate probing the
		# wrong one. `healthy=` registers one that is quiet on both, which is
		# what a traceback quoting a working sibling looks like, and
		# `reports()` sets either stream explicitly.
		self.errors = lambda recurse=True: "  Error: something"
		self.warnings = lambda recurse=True: ""
		self._pars = list(pars)

	def add_par(self, par):
		"""Attach a parameter to this operator, as a real one always has."""

		self._pars.append(par)
		return par

	def pars(self, pattern="*"):
		"""Return attached parameters matching ``pattern``, as ``OP.pars`` does."""

		return [par for par in self._pars if fnmatch.fnmatchcase(par.name, pattern)]

	def findChildren(self, name=None, depth=None):
		"""Return registered operators that are descendants of this one.

		Mirrors ``OP.findChildren`` closely enough to tell the two search
		shapes apart: ``depth=1`` stays one level down, while omitting
		``depth`` walks the whole subtree — the difference the ``get_nodes``
		fix depends on. ``name`` is a glob matched against the child name,
		case-insensitively, as TouchDesigner's own pattern matching is.
		"""

		prefix = self.path.rstrip("/") + "/"
		matches = []
		for candidate in sorted(_fake_td.ops.values(), key=lambda op: op.path):
			if not candidate.path.startswith(prefix):
				continue
			relative = candidate.path[len(prefix) :]
			# An empty tail means `candidate` is this operator itself, which
			# only the root path can produce (prefix "/"). Never a child.
			if not relative:
				continue
			if depth is not None and relative.count("/") >= depth:
				continue
			if name is not None and not fnmatch.fnmatchcase(
				candidate.name.lower(), name.lower()
			):
				continue
			matches.append(candidate)
		return matches

	def without_streams(self):
		"""Drop both message streams, as an older TouchDesigner build has."""

		del self.errors
		del self.warnings
		return self

	def reports(self, errors="", warnings=""):
		"""Give this operator messages of its own, as TouchDesigner would.

		An operator that is fine returns an empty string, which is the
		evidence that separates a real anchor from a path quoted in somebody
		else's traceback.
		"""

		return self.with_streams(errors=errors, warnings=warnings)

	def with_streams(self, errors=None, warnings=None):
		"""Attach message streams. A string is returned; an Exception raises."""

		def make(value):
			def stream(recurse=True):
				if isinstance(value, Exception):
					raise value
				return value

			return stream

		if errors is not None:
			self.errors = make(errors)
		if warnings is not None:
			self.warnings = make(warnings)
		return self


class FakeTd:
	"""Stands in for the ``td`` module, backed by a dict of operators."""

	def __init__(self):
		self.ops: dict[str, FakeOp] = {}
		self.op_raises = False
		self.op_raises_for: set[str] = set()
		# path -> the path td.op() answers with, as a glob match would
		self.answer_with: dict[str, str] = {}

	def op(self, path: str):
		# td.op() takes a glob, so malformed text reaching it can raise.
		if self.op_raises or path in self.op_raises_for:
			raise RuntimeError(f"bad pattern: {path}")
		if path in self.answer_with:
			return self.ops.get(self.answer_with[path])
		if path in self.ops:
			return self.ops[path]
		# A pattern returns whichever operator it matched, as TouchDesigner
		# does — the behaviour the exact-match check exists to reject.
		matches = fnmatch.filter(sorted(self.ops), path)
		return self.ops[matches[0]] if matches else None


_fake_td = FakeTd()
_td_module = types.ModuleType("td")
_td_module.op = lambda path: _fake_td.op(path)
_td_module.ops = lambda *paths: [n for p in paths if (n := _fake_td.op(p))]
_td_module.ParMode = FakeParMode
_td_module.OP = FakeOp
sys.modules.setdefault("td", _td_module)


@pytest.fixture
def scene():
	"""Build a fake project and return the node a report would be queried on."""

	def make(
		queried: str = "/project1/probe",
		ops=(),
		op_type: str = "baseCOMP",
		healthy=(),
		inputs: int = 1,
		outputs: int = 1,
	):
		_fake_td.ops.clear()
		_fake_td.op_raises = False
		_fake_td.op_raises_for = set()
		_fake_td.answer_with = {}
		for path in ops:
			_fake_td.ops[path] = FakeOp(path, inputs=inputs, outputs=outputs)
		for path in healthy:
			_fake_td.ops[path] = FakeOp(
				path, inputs=inputs, outputs=outputs
			).with_streams(errors="", warnings="")
		node = FakeOp(queried, op_type, inputs=inputs, outputs=outputs)
		_fake_td.ops[queried] = node
		return node

	yield make
	_fake_td.ops.clear()
	_fake_td.op_raises = False
	_fake_td.op_raises_for = set()
	_fake_td.answer_with = {}


@pytest.fixture
def td_stub():
	"""Direct handle on the stub, for tests that need td.op() to misbehave."""

	return _fake_td
