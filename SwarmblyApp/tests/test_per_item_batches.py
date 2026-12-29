"""0.10.0b2: Spanish per-item batches and one-line numbered lists reach the swarm.

On 29 December 2026, «Para cada uno de los siguientes países, indica solo el
nombre de su capital: 1. Perú 2. Chile 3. Kenia 4. Noruega 5. Japón» ran
locally in LAN mode with a worker connected: the upstream router's cues are
English only (score 0.44 against 0.62), and a numbered list typed on one line
was not seen as a batch.
"""

from __future__ import annotations

import pytest

from swarmbly_app.engine.admission import (admit, normalise_inline_numbered,
                                           per_item_operation)

CAPITALS = ("Para cada uno de los siguientes países, indica solo el nombre de "
            "su capital: 1. Perú 2. Chile 3. Kenia 4. Noruega 5. Japón")
SCRIPTS = ("Crea un script de python con tres componentes separados pero que se "
           "vinculen para llevar a cabo una tarea completa de procesamiento de una "
           "base de datos. La tabla esta en formato csv y tiene seis columnas. El "
           "primer script debe buscar todos los datos faltantes y poner NA en estos "
           "espacios vacíos, el segundo script debe tabular de manera anidada la "
           "primera y segunda columna en orden alfabético, y el tercer script debe "
           "exportar la tabla en formatos tsv y xlsx.")


class TestInlineNumbered:
    def test_a_one_line_numbered_batch_becomes_lines(self):
        assert normalise_inline_numbered(CAPITALS) == (
            "Para cada uno de los siguientes países, indica solo el nombre de su "
            "capital:\n1. Perú\n2. Chile\n3. Kenia\n4. Noruega\n5. Japón")

    def test_it_is_admitted_as_a_batch(self):
        adm = admit(CAPITALS, n_max=16, n_workers=2, min_items_per_fragment=3)
        assert adm.admitted and adm.path == "enumerated"
        assert len(adm.items) == 5 and adm.n_tasks == 2

    @pytest.mark.parametrize("prompt", [
        "Capitales: 1. Perú 3. Chile 4. Kenia",            # numbers with a gap
        "Capitales 1. Perú 2. Chile 3. Kenia",             # no operation first
        "Capitales: 1. Perú 2. Chile",                     # too few items
        ("Revisa: 1. la introducción completa del trabajo con todos sus "
         "detalles y matices 2. el método 3. los resultados"),  # long item
        "En 2019 hubo 3. elecciones y 4. reformas.",       # prose with numbers
        "Pasos:\n1. abrir\n2. leer\n3. cerrar",            # already one per line
    ])
    def test_other_shapes_are_left_alone(self, prompt):
        assert normalise_inline_numbered(prompt) is None

    def test_per_item_cues_in_several_languages(self):
        assert per_item_operation(CAPITALS)
        assert per_item_operation("Give one fact for each item: a, b, c")
        assert per_item_operation("Pour chaque pays : …")
        assert not per_item_operation("Escribe un ensayo sobre los países andinos")


class TestRouting:
    def _orch(self, app_state):
        from swarmbly_app.engine.orchestrator import Orchestrator
        # The swarm may receive fragments (otherwise the egress gate answers
        # locally before the router is asked).
        app_state.config.update({"privacy.tier": "GLOBAL"})
        return Orchestrator(app_state.nodes, app_state.bus, None,
                            app_state.config.all)

    def test_a_spanish_per_item_batch_is_decomposable(self, app_state):
        out = self._orch(app_state).run(CAPITALS, mode="lan")
        router = out["metadata"]["router"]
        assert router["decomposable"] is True
        assert router["override"] == "per_item_batch"
        # No worker in this test: it runs locally for that reason, not
        # because the router refused it.
        assert out["routed"] == "local"
        assert "not decomposable" not in out["reason"]

    def test_the_override_can_be_switched_off(self, app_state):
        app_state.config.update({"swarm.per_item_batches": False})
        out = self._orch(app_state).run(CAPITALS, mode="lan")
        assert out["metadata"]["router"]["decomposable"] is False
        assert "not decomposable" in out["reason"]

    def test_linked_components_of_one_program_stay_whole(self, app_state):
        """Three scripts that must work together are one task: splitting them
        across models would break the interfaces between them."""
        out = self._orch(app_state).run(SCRIPTS, mode="lan")
        assert out["metadata"]["router"]["decomposable"] is False
        assert out["metadata"]["router"]["override"] == ""


def test_the_capitals_batch_runs_on_a_circle_worker(tmp_path):
    """End to end on two nodes: the Spanish batch goes to the worker."""
    from test_relay import join_circle, make_node

    owner, _ = make_node(tmp_path, "batch_owner", worker=True)
    member, _ = make_node(tmp_path, "batch_member")
    try:
        join_circle(owner, member)
        conv = member.chat.create_conversation(mode="lan")
        member.chat.send(conv["id"], CAPITALS, mode="lan", run_async=False)
        final = member.chat.get_messages(conv["id"])[-1]
        meta = final["meta"]
        assert meta["status"] == "done", meta
        assert meta["executed"] == "distributed", meta.get("note")
        assert meta["swarm"]["router"]["override"] == "per_item_batch"
        assert {a["node"] for a in meta["swarm"]["attempts"]} == {
            owner.identity.node_id[:12]}
    finally:
        member.stop()
        owner.stop()
