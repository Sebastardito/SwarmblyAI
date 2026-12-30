"""0.10.0b8: after closing, updating or renewing, two paired computers find
each other again by themselves.

On 30 December 2026 the owner renewed the circle while the other Mac was
closed. The App said «unreachable: older version», «Test» failed, and the next
question would have been answered alone, although everything worked: the member
only had to receive the new version.
"""

from __future__ import annotations

from swarmbly_app.p2p import connectivity
from swarmbly_app.state import AppState
from conftest import FakeBackend
from test_relay import (add_relay, join_circle, nodes, relay,  # noqa: F401
                        relay_required, send_task, wait_for)


def reopen(tmp_path, name):
    """The same computer, started again on its own data folder."""
    state = AppState(str(tmp_path / name))
    state.backends.resolve = lambda cfg=None: FakeBackend()  # type: ignore[method-assign]
    state.start_p2p()
    return state


def member_row(state, node_id):
    return next(m for c in state.circles.connectivity_payload()["circles"]
                for m in c["members"] if m["node_id"] == node_id)


def test_a_member_that_missed_a_renewal_is_updated_before_the_answer(tmp_path, nodes):  # noqa: F811
    worker, _ = nodes("worker", worker=True)
    owner, _ = nodes("owner")
    # the owner of the circle asks; the member with the models was closed
    circle = owner.circles.create_circle("Casa")
    invite = owner.circles.invite(
        circle["circle_id"], endpoints=[f"127.0.0.1:{owner.nodes.listen_port}"])
    worker.circles.accept_invitation(
        invite["code"], endpoints=[f"127.0.0.1:{worker.nodes.listen_port}"])
    cid, member_id = circle["circle_id"], worker.identity.node_id
    assert wait_for(lambda: owner.circles.list_payload()["circles"][0]["pending_joins"])
    owner.circles.approve(cid, member_id)
    assert wait_for(lambda: owner.nodes.available_workers())
    assert wait_for(lambda: cid in worker.circles.manifests)

    worker.stop()
    assert wait_for(lambda: not owner.nodes.peers[member_id].connected)
    before = owner.circles.manifests[cid]["version"]
    owner.circles.renew(cid)
    assert owner.circles.manifests[cid]["version"] == before + 1
    # nothing has failed: it is not connected, and that is all
    row = member_row(owner, member_id)
    assert (row["reachability"], row["reason"]) == (
        connectivity.REACH_IDLE, connectivity.R_NOT_TRIED)

    again = reopen(tmp_path, "worker")
    try:
        assert again.circles.manifests[cid]["version"] == before
        result = owner.circles.probe(cid, member_id)
        assert result["ok"], result
        assert owner.nodes.peers[member_id].admitted
        assert wait_for(lambda: again.circles.manifests[cid]["version"] == before + 1)
        assert send_task(owner)["meta"]["executed"] == "distributed"
    finally:
        again.stop()


@relay_required
def test_two_computers_connect_when_they_start_without_a_question(
        tmp_path, nodes, relay, monkeypatch):  # noqa: F811
    from swarmbly_app.p2p.node import NodeManager
    owner, _ = nodes("start_owner", worker=True)
    member, _ = nodes("start_member")
    harness = relay(owner.circles._relay_publish_dir())
    circle = join_circle(owner, member)
    add_relay(owner, member, circle, harness.address)
    cid = circle["circle_id"]
    assert wait_for(lambda: owner.nodes.relay_status(cid)["status"] == "connected")
    member.stop()
    owner_id, member_id = owner.identity.node_id, member.identity.node_id
    assert wait_for(lambda: not owner.nodes.peers[member_id].connected)
    owner.circles.renew(cid)

    async def no_direct(self, host, port, *args, **kwargs):
        return None
    monkeypatch.setattr(NodeManager, "_connect", no_direct)
    again = reopen(tmp_path, "start_member")
    try:
        assert wait_for(lambda: (owner_id in again.nodes.peers
                                 and again.nodes.peers[owner_id].connected
                                 and again.nodes.peers[owner_id].admitted), timeout=20)
        assert again.nodes.peers[owner_id].transport == "relayed"
        assert member_row(owner, member_id)["reason"] == ""
    finally:
        again.stop()


def test_starting_does_not_connect_when_it_is_switched_off(app_state):
    import asyncio
    app_state.config.update({"circle.connect_on_start": False})
    asked: list = []

    async def ensure(*args):
        asked.append(args)
    app_state.nodes._ensure_circle_peers_async = ensure
    asyncio.run(app_state.nodes._connect_on_start("c" * 12))
    assert asked == []
