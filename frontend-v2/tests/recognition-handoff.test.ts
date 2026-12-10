import {afterEach,expect,it,vi} from 'vitest';
import {recognizeSource} from '../src/real/api';
afterEach(()=>vi.unstubAllGlobals());
it('hands baseline, immutable original and both evidence artifacts to one review without repeating recognition',async()=>{
 const original=new File(['pdf'],'original.pdf',{type:'application/pdf'});
 const baseline=btoa('<baseline/>'), recovered=btoa('<recovered/>');
 const job=(o:object)=>new Response(JSON.stringify(o));
 const draft={musicxml_base64:recovered,baseline_musicxml_base64:baseline,provider:'audiveris',profile:'SATB',warnings:[],omr_artifact:{data_base64:btoa('evidence')},semantic_evidence_artifact:{data_base64:btoa('analysis')}};
 const fetcher=vi.fn().mockResolvedValueOnce(job({id:'j1'})).mockResolvedValueOnce(job({status:'running',percent:40,step:'Step 8/20: LEDGERS',step_index:7,steps:['A','B']})).mockResolvedValueOnce(job({status:'done',percent:100,step:'Done',step_index:2,steps:['A','B'],result:draft})).mockResolvedValueOnce(new Response(JSON.stringify({id:'r1',revision:0,musicxml_base64:recovered})));
 vi.stubGlobal('fetch',fetcher);
 const seen:unknown[]=[];
 const result=await recognizeSource(original,'SATB',p=>seen.push(p),1);
 expect(seen).toEqual([{percent:40,step:'Step 8/20: LEDGERS',index:7,steps:['A','B']},{percent:100,step:'Done',index:2,steps:['A','B']}]);
 expect(fetcher).toHaveBeenCalledTimes(4);
 expect(fetcher.mock.calls[0][0]).toBe('/api/v1/recognize/jobs');
 expect(fetcher.mock.calls[1][0]).toBe('/api/v1/recognize/jobs/j1');
 const request=fetcher.mock.calls[0][1].body as FormData;
 expect(request.get('profile')).toBe('SATB');
 const form=fetcher.mock.calls[3][1].body as FormData;
 expect(await (form.get('musicxml') as Blob).text()).toBe('<baseline/>');
 expect(await (form.get('source') as Blob).text()).toBe('pdf');
 expect(await (form.get('omr') as Blob).text()).toBe('evidence');
 expect(await (form.get('analysis_omr') as Blob).text()).toBe('analysis');
 expect(result.review.xml).toBe('<recovered/>');
});
it('reports OMR failure without creating a fake score or retrying',async()=>{
 const fetcher=vi.fn().mockResolvedValue(new Response(JSON.stringify({detail:'Recognition timed out'}),{status:504}));vi.stubGlobal('fetch',fetcher);
 await expect(recognizeSource(new File(['x'],'score.pdf'),'SATB',undefined,1)).rejects.toThrow('Recognition timed out');expect(fetcher).toHaveBeenCalledTimes(1);
});
it('surfaces a failed background job',async()=>{
 const fetcher=vi.fn().mockResolvedValueOnce(new Response(JSON.stringify({id:'j'}))).mockResolvedValueOnce(new Response(JSON.stringify({status:'error',percent:40,step:'x',error:{detail:'Recognition failed.'}})));vi.stubGlobal('fetch',fetcher);
 await expect(recognizeSource(new File(['x'],'s.png'),'SATB',undefined,1)).rejects.toThrow('Recognition failed.');
});
