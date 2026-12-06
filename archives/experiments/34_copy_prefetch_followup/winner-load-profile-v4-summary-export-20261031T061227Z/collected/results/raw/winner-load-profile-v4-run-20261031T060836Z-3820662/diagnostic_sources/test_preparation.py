"""Pure address-role/model checks. Never load a target library or inspect assembly."""
from classify import range_role,percentile
import ast,json,unittest
from pathlib import Path
class Preparation(unittest.TestCase):
 def test_range_boundaries_and_specific_panel(self):
  rr=[{'name':'scratch_allocation','begin':1000,'bytes':1000},{'name':'packed_input','begin':1024,'bytes':800},{'name':'packed6_weights','begin':3000,'bytes':24}]
  for address,expected in [(999,'outside_recorded_buffers'),(1000,'scratch_allocation'),(1024,'packed_input'),(1823,'packed_input'),(1824,'scratch_allocation'),(1999,'scratch_allocation'),(2000,'outside_recorded_buffers'),(3000,'packed6_weights'),(3023,'packed6_weights'),(3024,'outside_recorded_buffers')]:self.assertEqual(range_role(address,rr)[0],expected)
 def test_packed6_inverse(self):
  for group in range(42):
   for k in range(256):
    for lane in range(6):
     index=(group*256+k)*6+lane;self.assertEqual((index//6)%256,k);self.assertEqual(index//(256*6)*6+index%6,group*6+lane)
 def test_sampling_scope_and_no_multiplex(self):
  c=json.loads((Path(__file__).parent/'config.json').read_text());self.assertEqual(c['processes']*2*len(c['events'])*len(c['variants']),24);self.assertEqual([v['id'] for v in c['variants']],[0,1]);self.assertEqual([e['ldlat'] for e in c['events']],[30,128]);self.assertGreaterEqual(c['minimum_record_ns'],50000000)
 def test_source_syntax(self):
  for p in Path(__file__).parent.glob('*.py'):ast.parse(p.read_text())
 def test_quantiles_empty_and_extremes(self):
  self.assertIsNone(percentile([], .9));self.assertEqual(percentile([10,1,5],0),1);self.assertEqual(percentile([10,1,5],1),10)
if __name__=='__main__':unittest.main(verbosity=2)
