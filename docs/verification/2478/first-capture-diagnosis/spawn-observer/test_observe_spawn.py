"""Two CPU contracts for forwarding and exception/restoration, no Unreal stubs."""
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import types
import unittest
from unittest.mock import patch
from observe_spawn import observe_render_spawn


class ObserverContracts(unittest.TestCase):
    def fixture(self, root, fail=False):
        source = root / 'screenshot_level.py'
        source.write_text('fixture source identity\n')
        module = types.ModuleType('owned_screenshot_level')
        module.__file__ = str(source)
        calls, exception = [], RuntimeError('owned spawn failed')
        def native_spawn(*args, **kwargs):
            calls.append((args, kwargs))
            if fail:
                raise exception
            return result
        result = object()
        module.__dict__.update(native_spawn=native_spawn, calls=calls)
        exec('def spawn(*args, **kwargs):\n return native_spawn(*args, **kwargs)\n'
             'def render_view(world, out_dir, name, *args, **kwargs):\n return spawn(*args, **kwargs)\n', module.__dict__)
        return module, source, calls, result, exception

    def test_normal_forwarding_and_restore(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            module, source, calls, result, _ = self.fixture(root)
            originals = (module.spawn, module.render_view)
            token = object()
            with observe_render_spawn(module, source, sha256(source.read_bytes()).hexdigest(), root/'raw.jsonl', ('winter','summer','return')):
                for name in ('winter', 'summer', 'return'):
                    self.assertIs(module.render_view(None, tmp, name, token, identity=token), result)
            self.assertIs(module.spawn, originals[0])
            self.assertIs(module.render_view, originals[1])
            self.assertEqual(len(calls), 3)
            for args, kwargs in calls:
                self.assertIs(args[0], token)
                self.assertIs(kwargs['identity'], token)
            events = [json.loads(x)['event'] for x in (root/'raw.jsonl').read_text().splitlines()]
            self.assertEqual(events, ['observer-enter'] + ['render-begin','spawn-before','spawn-after','render-end']*3 + ['observer-restored'])

    def test_error_identity_and_finally_restore(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            module, source, calls, _, error = self.fixture(root, fail=True)
            originals = (module.spawn, module.render_view)
            dumps = json.dumps
            def failing_error_sink(value, **kwargs):
                if value.get('event') == 'spawn-error':
                    raise OSError('intentional diagnostic write failure')
                return dumps(value, **kwargs)
            with self.assertRaises(RuntimeError) as raised:
                with patch('observe_spawn.json.dumps', side_effect=failing_error_sink):
                    with observe_render_spawn(module, source, sha256(source.read_bytes()).hexdigest(), root/'raw.jsonl', ('winter','summer','return')):
                        module.render_view(None, tmp, 'winter', 'exact', flag=3)
            self.assertIs(raised.exception, error)
            self.assertEqual(calls, [(('exact',), {'flag': 3})])
            self.assertIs(module.spawn, originals[0])
            self.assertIs(module.render_view, originals[1])
            rows = [json.loads(x) for x in (root/'raw.jsonl').read_text().splitlines()]
            self.assertEqual([x['event'] for x in rows], ['observer-enter','render-begin','spawn-before','render-error','observer-restored'])
            self.assertTrue(rows[-1]['spawnRestored'] and rows[-1]['renderRestored'])


if __name__ == '__main__':
    unittest.main(verbosity=2)
