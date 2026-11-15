##
# Copyright 2015-2026 Ghent University
#
# This file is part of EasyBuild,
# originally created by the HPC team of Ghent University (http://ugent.be/hpc/en),
# with support of Ghent University (http://ugent.be/hpc),
# the Flemish Supercomputer Centre (VSC) (https://www.vscentrum.be),
# Flemish Research Foundation (FWO) (http://www.fwo.be/en)
# and the Department of Economy, Science and Innovation (EWI) (http://www.ewi-vlaanderen.be/en).
#
# https://github.com/easybuilders/easybuild
#
# EasyBuild is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation v2.
#
# EasyBuild is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with EasyBuild.  If not, see <http://www.gnu.org/licenses/>.
##
"""
Unit tests for general aspects of the EasyBuild framework

@author: Kenneth hoste (Ghent University)
@author: Rohit Goswami
"""
import os
import shlex
import shutil
import sys
from test.framework import REPO_ROOT
from test.framework.utilities import EnhancedTestCase, TestLoaderFiltered
from unittest import TextTestRunner

import easybuild
import easybuild.framework
import easybuild.tools.repository.filerepo
from easybuild.tools.build_log import EasyBuildError
from easybuild.tools.filetools import change_dir, mkdir, read_file, write_file
from easybuild.tools.run import run_shell_cmd
from easybuild.tools.utilities import import_available_modules, only_if_module_is_available


class GeneralTest(EnhancedTestCase):
    """Test for general aspects of EasyBuild framework."""

    def test_error_reporting(self):
        """Make sure error reporting is done correctly (no more log.error, log.exception)."""
        # easybuild.framework.__file__ provides location to <prefix>/easybuild/framework/__init__.py
        easybuild_loc = os.path.dirname(os.path.dirname(os.path.abspath(easybuild.framework.__file__)))

        log_method_regexes = [
            r"log\.error\(",
            r"log\.exception\(",
            r"log\.raiseException\(",
        ]

        for dirpath, _, filenames in os.walk(easybuild_loc):
            # don't check Python modules in easybuild.base namespace (ingested vsc-base)
            if not dirpath.endswith('easybuild/base'):
                for filename in [f for f in filenames if f.endswith('.py')]:
                    path = os.path.join(dirpath, filename)
                    txt = read_file(path)
                    for regex in log_method_regexes:
                        self.assertNotRegex(txt, regex)

    def test_only_if_module_is_available(self):
        """Test only_if_module_is_available decorator."""
        @only_if_module_is_available('easybuild')
        def foo():
            pass

        foo()

        @only_if_module_is_available(('nosuchmoduleoutthere', 'easybuild'))
        def foo2():
            pass

        foo2()

        @only_if_module_is_available('nosuchmoduleoutthere', pkgname='nosuchpkg')
        def bar():
            pass

        err_pat = r"None of the specified modules \(nosuchmoduleoutthere\) is available.*"
        err_pat += r"package nosuchpkg.*pypi/nosuchpkg"
        self.assertRaisesRegex(EasyBuildError, err_pat, bar)

        @only_if_module_is_available(('nosuchmodule', 'anothernosuchmodule'))
        def bar2():
            pass

        err_pat = r"ImportError: None of the specified modules \(nosuchmodule, anothernosuchmodule\) is available"
        self.assertRaisesRegex(EasyBuildError, err_pat, bar2)

        class Foo():
            @only_if_module_is_available('thisdoesnotexist', url='http://example.com')
            def foobar(self):
                pass

        err_pat = r"None of the specified modules \(thisdoesnotexist\) is available "
        err_pat += r"\(available from http://example.com\)"
        self.assertRaisesRegex(EasyBuildError, err_pat, Foo().foobar)

    def test_docstrings(self):
        """Make sure tags included in docstrings are correctly formatted."""
        # easybuild.framework.__file__ provides location to <prefix>/easybuild/framework/__init__.py
        easybuild_loc = os.path.dirname(os.path.dirname(os.path.abspath(easybuild.framework.__file__)))

        docstring_patterns = [
            "@author",
            "@param",
            "@return",
        ]

        for dirpath, _, filenames in os.walk(easybuild_loc):
            for filename in [f for f in filenames if f.endswith('.py')]:
                # script that translates @param into :param ...: contains @param, so just skip that
                if filename == 'fix_docs.py':
                    continue

                path = os.path.join(dirpath, filename)
                txt = read_file(path)
                for pattern in docstring_patterns:
                    self.assertNotIn(pattern, txt)

    def test_import_available_modules(self):
        """Test for import_available_modules function."""

        res = import_available_modules('easybuild.tools.repository')
        self.assertEqual(len(res), 5)
        # don't check all, since some required specific Python packages to be installed...
        self.assertIn(easybuild.tools.repository.filerepo, res)

        # replicate situation where import_available_modules failed when running in directory where modules are located
        # cfr. https://github.com/easybuilders/easybuild-framework/issues/2659
        #      and https://github.com/easybuilders/easybuild-framework/issues/2742
        test123 = os.path.join(self.test_prefix, 'test123')
        mkdir(test123)
        write_file(os.path.join(test123, '__init__.py'), '')
        write_file(os.path.join(test123, 'one.py'), '')
        write_file(os.path.join(test123, 'two.py'), '')
        write_file(os.path.join(test123, 'three.py'), '')

        # this test relies on having an empty entry in sys.path (which represents the current working directory)
        # may not be there (e.g. when testing with Python 3.7)
        if '' not in sys.path:
            sys.path.insert(0, '')

        change_dir(self.test_prefix)
        res = import_available_modules('test123')

        import test123.one
        import test123.two
        import test123.three
        self.assertEqual([test123.one, test123.three, test123.two], res)

    def test_vendored_packages(self):
        """Smoke-test for vendored packages"""
        from easybuild.tools import tomllib
        from easybuild.tools.filetools import dump_toml
        # Example from toml.io
        res = tomllib.loads('''
            title = "TOML Example"
            description = """Test
                this\u1234
            """

            [owner]
            name = "Tom Preston-Werner"
            dob = 1979-05-27T07:32:00-08:00
            odt1 = 1979-05-27T07:32:00Z

            [database]
            enabled = true
            ports = [ 8000, 8001, 8002 ]
            data = [ ["delta", "phi"], [3.14] ]
            temp_targets = { cpu = { x = 79.5 }, case = -inf }

            [servers]
            [servers.alpha]
            role = "frontend"
            [servers.beta]
            role = "backend"

            [[products]]
            name = "Hammer"
            [[products]]
            [[products]]
            name = "Nail"
        ''')
        self.assertTrue(res)  # Should just be non-empty
        # Dumping should round-trip
        res_str = dump_toml(res)
        res_parsed = tomllib.loads(res_str)
        self.assertEqual(res_parsed, res)

    def _eb_wrapper_script(self):
        """Location of the eb wrapper this test should exercise."""
        eb_script = os.path.join(str(REPO_ROOT), 'eb')
        if not os.path.isfile(eb_script):
            # Installed test run: the wrapper is the 'eb' script on $PATH, not next to site-packages.
            eb_script = shutil.which('eb')
        if not eb_script:
            self.skipTest("eb wrapper script not found")
        return eb_script

    def _eb_wrapper_env(self, pythonpath):
        """Minimal environment for running the eb wrapper outside the test process."""
        return {
            'HOME': os.environ.get('HOME', '/tmp'),
            'LANG': os.environ.get('LANG', 'C.UTF-8'),
            'PATH': '/usr/bin:/bin',
            'PYTHONPATH': pythonpath,
            'EB_INSTALLPYTHON': sys.executable,
        }

    def _easybuild_parent_dir(self):
        """Directory that must be on PYTHONPATH for 'import easybuild' to work."""
        return os.path.dirname(os.path.dirname(os.path.abspath(easybuild.__file__)))

    def test_eb_wrapper_skips_shadowed_stdlib(self):
        """A foreign traceback.py must not pin eb to a Python that cannot import it.

        easybuild.framework imports without touching traceback, so the old probe kept
        $EB_INSTALLPYTHON and 'eb --version' then died in easybuild.main. Python 3.14's
        traceback.py fails on Python < 3.13 with 'No module named _colorize'.
        """
        foreign = os.path.join(self.test_prefix, 'foreign-stdlib')
        mkdir(foreign)
        # Same failure Python 3.14's traceback.py hits on Python < 3.13 (no _colorize module).
        write_file(os.path.join(foreign, 'traceback.py'),
                   'raise ModuleNotFoundError("No module named \'_colorize\'")\n')

        easybuild_parent = self._easybuild_parent_dir()
        shadowed = os.pathsep.join([foreign, easybuild_parent])
        eb_script = self._eb_wrapper_script()

        # No later candidate can import traceback either: report the real error.
        env = self._eb_wrapper_env(shadowed)
        res = run_shell_cmd("%s --version" % shlex.quote(eb_script), fail_on_error=False, env=env,
                            work_dir=self.test_prefix)
        self.assertNotEqual(res.exit_code, 0)
        self.assertIn("No compatible 'python' command found", res.output)
        self.assertIn("No module named '_colorize'", res.output)
        self.assertIn('PYTHONPATH', res.output)
        self.assertIn('do not point at another Python', res.output)

        # A later 'python3' that does not see the foreign stdlib is used instead.
        wrapper_dir = os.path.join(self.test_prefix, 'bin')
        mkdir(wrapper_dir)
        wrapper = os.path.join(wrapper_dir, 'python3')
        write_file(wrapper, '\n'.join([
            '#!/bin/bash',
            'export PYTHONPATH=%s' % shlex.quote(easybuild_parent),
            'exec %s "$@"' % shlex.quote(sys.executable),
            '',
        ]))
        os.chmod(wrapper, 0o755)
        env['PATH'] = os.pathsep.join([wrapper_dir, '/usr/bin', '/bin'])
        env['EB_VERBOSE'] = '1'
        res = run_shell_cmd("%s --version" % shlex.quote(eb_script), fail_on_error=False, env=env,
                            work_dir=self.test_prefix)
        self.assertEqual(res.exit_code, 0, res.output)
        self.assertIn('This is EasyBuild', res.output)
        self.assertIn('cannot import the standard library', res.output)
        self.assertIn('No module named \'_colorize\'', res.output)
        self.assertIn('Selected Python command: python3 ', res.output)
        self.assertNotIn("Selected Python command: %s" % sys.executable, res.output)

    def test_eb_wrapper_missing_easybuild_stays_quiet(self):
        """Not having EasyBuild installed is still the short 'no compatible python' error."""
        eb_script = self._eb_wrapper_script()
        # Shadow the installed package too: a non-package easybuild.py makes the probe take the
        # "not installed" path (exit 2) instead of running a Python that has EasyBuild on sys.path.
        shadowed = os.path.join(self.test_prefix, 'not-a-package')
        mkdir(shadowed)
        write_file(os.path.join(shadowed, 'easybuild.py'), '"""Not the EasyBuild package."""\n')
        env = self._eb_wrapper_env(shadowed)
        res = run_shell_cmd("%s --version" % shlex.quote(eb_script), fail_on_error=False, env=env,
                            work_dir=self.test_prefix)
        self.assertNotEqual(res.exit_code, 0)
        self.assertIn("No compatible 'python' command found", res.output)
        self.assertNotIn('standard library', res.output)
        self.assertNotIn('Traceback (most recent call last)', res.output)


def suite(loader=None):
    """ returns all the testcases in this module """
    if loader:
        return loader.loadTestsFromTestCase(GeneralTest)
    else:
        return TestLoaderFiltered().loadTestsFromTestCase(GeneralTest, sys.argv[1:])


if __name__ == '__main__':
    res = TextTestRunner(verbosity=1).run(suite())
    sys.exit(len(res.failures))
