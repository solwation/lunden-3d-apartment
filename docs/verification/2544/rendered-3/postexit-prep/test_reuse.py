"""Only two new reuse contract groups. No old image/protocol suites or native entrypoints."""
import copy
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile
import time
import unittest
import validate_postexit as validator

HERE = Path(__file__).resolve().parent
OLD = HERE.parents[1] / 'rendered-2'
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()


def write(path, value):
    path.write_text(json.dumps(value, indent=2)+'\n')


def fixture(root):
    origin = root/'historical'
    origin.mkdir()
    history = json.loads((OLD/'successful-prerequisites.json').read_text())
    for name, row in history['inputs'].items():
        target = origin/name
        shutil.copyfile(row['path'], target)
        os.utime(target, ns=(row['mtimeNs'],row['mtimeNs']))  # ONLY synthetic test copies.
        row['path'] = str(target)
    config = json.loads((origin/'config.json').read_text())
    config['cacheManifest'] = str(origin/'current-world-manifest.json')
    write(origin/'config.json',config)
    row = history['inputs']['config.json']
    row['sha256'] = sha(origin/'config.json')
    os.utime(origin/'config.json',ns=(row['mtimeNs'],row['mtimeNs']))
    history['originAttempt'] = str(origin)
    ui = root/'actual-ui.json'
    shutil.copyfile(OLD/'ui-result.json',ui)
    stamp = history['inputs']['ui-result.json']['mtimeNs']
    os.utime(ui,ns=(stamp,stamp))
    history['actualUiPath'] = str(ui)
    reuse = root/'successful-prerequisites.json'
    write(reuse,history)
    outcome = root/'exit-summary.json'
    shutil.copyfile(OLD/'exit-summary.json',outcome)
    stamp = (OLD/'exit-summary.json').stat().st_mtime_ns
    os.utime(outcome,ns=(stamp,stamp))
    contract = {'reusedPrerequisites':{'path':str(reuse),'sha256':sha(reuse)},'uiResult':str(ui),
                'historicalExit':{'path':str(outcome),'sha256':sha(outcome),'mtimeNs':stamp}}
    current = copy.deepcopy(config)
    current.update(reusedPrerequisites=str(reuse),reusedPrerequisitesSha256=sha(reuse),worldManifestSHA=validator.WORLD)
    return contract,current,time.time_ns(),reuse


def new_index():
    return {'tests':[{'fullTestPath':validator.TESTS[0],'state':'Success'}],
            'succeeded':1,'succeededWithWarnings':0,'failed':0,'notRun':0,'inProcess':0}


class ReuseContracts(unittest.TestCase):
    def test_exact_historical_success_and_single_new_zz(self):
        with tempfile.TemporaryDirectory(dir=HERE) as tmp:
            contract,current,start,_ = fixture(Path(tmp))
            result = validator.validate_history(contract,current,start)
            self.assertTrue(result['historical'])
            self.assertFalse(result['newInvocationResults'])
            self.assertEqual(result['originalNativeExitCode'],255)
            self.assertEqual(result['originalZZState'],'Fail')
            self.assertFalse(result['originalWholeAttemptPassed'])
            self.assertEqual(result['historicalTestedInputsChecked'],263)
            self.assertEqual(len(result['tests']),2)
            self.assertEqual(len(validator.new_automation(new_index())),1)

    def test_invalid_reuse_or_new_automation_fails_closed(self):
        faults = ['source','world','sha','ui-sha','named-ui-fail','mtime-retouch','pretend-historical-is-fresh','old-start']
        for fault in faults:
            with self.subTest(fault=fault), tempfile.TemporaryDirectory(dir=HERE) as tmp:
                root = Path(tmp)
                contract,current,start,reuse = fixture(root)
                history = json.loads(reuse.read_text())
                if fault=='source': current['source']='0'*40
                elif fault=='world': current['worldManifestSHA']='0'*64
                elif fault=='sha': contract['reusedPrerequisites']['sha256']=current['reusedPrerequisitesSha256']='0'*64
                elif fault=='ui-sha': Path(contract['uiResult']).write_text('{"wrong":"UI"}')
                elif fault=='named-ui-fail':
                    history['tests'][1]['state']='Fail'
                    write(reuse,history)
                elif fault=='mtime-retouch':
                    row = history['inputs']['ui-result.json']
                    os.utime(row['path'],ns=(row['mtimeNs']+1,row['mtimeNs']+1))
                elif fault=='pretend-historical-is-fresh':
                    row = history['inputs']['ui-result.json']
                    row['mtimeNs']=start+1000
                    os.utime(row['path'],ns=(row['mtimeNs'],row['mtimeNs']))
                    os.utime(contract['uiResult'],ns=(row['mtimeNs'],row['mtimeNs']))
                    write(reuse,history)
                else:
                    row = history['inputs']['test-start-receipt.json']
                    data = json.loads(Path(row['path']).read_text());data['testStartNs']=start+1
                    write(Path(row['path']),data);row['sha256']=sha(Path(row['path']))
                    os.utime(row['path'],ns=(row['mtimeNs'],row['mtimeNs']));write(reuse,history)
                if fault in ('named-ui-fail','pretend-historical-is-fresh','old-start'):
                    contract['reusedPrerequisites']['sha256']=current['reusedPrerequisitesSha256']=sha(reuse)
                with self.assertRaises((ValueError,KeyError)):
                    validator.validate_history(contract,current,start)
        for fault in ['fail','notrun','duplicate','wrong-name']:
            with self.subTest(newAutomation=fault):
                data=new_index()
                if fault=='fail':data['tests'][0]['state']='Fail';data['failed']=1
                elif fault=='notrun':data['notRun']=1
                elif fault=='duplicate':data['tests']*=2
                else:data['tests'][0]['fullTestPath']=validator.HISTORICAL_TESTS[0]
                with self.assertRaises(ValueError):validator.new_automation(data)


if __name__=='__main__':unittest.main(verbosity=2)
