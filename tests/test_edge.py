"""Simulate local Tailscale publication, including conflict and rollback shapes."""
import unittest
from unittest.mock import patch
from laddy import edge, model


def config(port, backend, is_public=False):
    host=f"test.tail.example.ts.net:{port}"
    return {"TCP":{str(port):{"HTTPS":True}},"Web":{host:{"Handlers":{"/":{"Proxy":f"http://127.0.0.1:{backend}"}}}},
            "AllowFunnel":{host:True} if is_public else {}}


def state(port="8443", access="funnel", host="test.tail.example.ts.net"):
    return model.propose(model.empty_state(),{"action":"save_route","route_id":"","domain":host,
        "path":"/","port":"9520","transport":"http","access":access,"edge_port":port})


class EdgeChecks(unittest.TestCase):
    def setUp(self):
        self.x=edge.Edge()
        hp=patch.object(self.x,"hostname",return_value="test.tail.example.ts.net")
        self.addCleanup(hp.stop); hp.start()

    def test_existing_unowned_and_scoped_ports_not_taken(self):
        d={"Foreground":{"placeholder":config(8443,9400)}}
        with patch.object(self.x,"snapshot",return_value=d):
            with self.assertRaisesRegex(ValueError,"gebruikt"):
                self.x.plan(model.empty_state(),state())

    def test_wrong_host_and_external_drift_rejected(self):
        with patch.object(self.x,"snapshot",return_value=config(8443,7643,True)):
            with self.assertRaisesRegex(ValueError,"hostnaam"):
                self.x.plan(model.empty_state(),state(host="elsewhere.test"))
            with self.assertRaisesRegex(ValueError,"gewijzigd"):
                self.x.plan(state(),model.empty_state())

    def test_changes_exact_selected_ports_and_checks_result(self):
        new=state()
        desired=model.ingress(new)[0]
        good=config(8443,desired["backend_port"],True)
        with patch.object(self.x,"snapshot",side_effect=[{},good]), patch.object(self.x,"run") as call:
            self.x.change(desired,True)
            call.assert_called_once_with(["funnel","--bg","--https=8443",edge.target(desired)])
        with patch.object(self.x,"snapshot",side_effect=[good,{}]),patch.object(self.x,"run") as call:
            self.x.change(desired,False)
            call.assert_called_once_with(["funnel","--https=8443","off"])
