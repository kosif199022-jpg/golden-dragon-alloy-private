import argparse, contextlib, io, unittest
from unittest.mock import patch, Mock
from living_pen import bootstrap as b

class BootstrapTests(unittest.TestCase):
    def state(self, isolated=True, status='missing'):
        return dict(ready=status=='available',isolated=isolated,modules={'numpy':status})
    @patch.object(b,'report')
    @patch.object(b.subprocess,'run')
    def test_check_no_install(self, run, report):
        report.return_value=self.state(); self.assertFalse(b.prepare()['ready']);run.assert_not_called()
    @patch.object(b,'report')
    @patch.object(b.subprocess,'run')
    def test_require_approval(self,run,report):
        report.return_value=self.state()
        with self.assertRaises(PermissionError): b.prepare(install=True)
        run.assert_not_called()
    @patch.object(b,'report')
    @patch.object(b.subprocess,'run')
    def test_no_global_install(self,run,report):
        report.return_value=self.state(False)
        with self.assertRaises(PermissionError): b.prepare(install=True,approved=True)
        run.assert_not_called()
    @patch.object(b,'report')
    @patch.object(b.subprocess,'run')
    def test_approved_missing_only(self,run,report):
        report.side_effect=[self.state(),self.state(status='available')]
        self.assertTrue(b.prepare(install=True,approved=True)['ready'])
        self.assertEqual(run.call_args.args[0][-1],b.PACKAGES['numpy'])
        self.assertIn('--only-binary=:all:',run.call_args.args[0])
    @patch.object(b,'report')
    @patch.object(b.subprocess,'run')
    def test_ready_or_broken(self,run,report):
        report.return_value=self.state(status='available');b.prepare(install=True,approved=True)
        report.return_value=self.state(status='broken')
        with self.assertRaises(ValueError): b.prepare(install=True,approved=True)
        run.assert_not_called()
    @patch.object(b,'probe',return_value='available')
    @patch.object(b.shutil,'which',return_value=None)
    def test_video_requires_tools(self,which,probe):
        self.assertFalse(b.report('video')['ready']);self.assertTrue(b.report('core')['ready'])
    @patch.object(b,'prepare')
    def test_startup_guard(self,prepare):
        action=Mock(return_value=0);p=argparse.ArgumentParser();subs=p.add_subparsers(required=True)
        sub=subs.add_parser('draw');sub.add_argument('--approve-write',action='store_true');sub.set_defaults(ext_func=action)
        b.register(p,subs)
        args=p.parse_args(['draw']);args.ext_func(args);prepare.assert_not_called()
        args=p.parse_args(['draw','--approve-write']);prepare.return_value=self.state()
        with contextlib.redirect_stdout(io.StringIO()): self.assertEqual(args.ext_func(args),4)
        prepare.return_value=self.state(status='available');self.assertEqual(args.ext_func(args),0)
    @patch.object(b,'prepare')
    def test_doctor_route(self,prepare):
        p=argparse.ArgumentParser();b.register(p,p.add_subparsers(required=True));prepare.return_value=self.state(status='available')
        args=p.parse_args(['bootstrap','--install','--approve-install'])
        with contextlib.redirect_stdout(io.StringIO()):self.assertEqual(args.ext_func(args),0)
        prepare.assert_called_once_with('core',True,True)
