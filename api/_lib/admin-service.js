// Authenticated Supabase boundary. Never uses or returns a service-role key.
const error = (status, message) => Object.assign(new Error(message), {status});
export function createAdminHandler({fetcher=fetch,env=process.env} = {}) {
  async function supabase(path, token, {method='GET',body,login=false} = {}) {
    const base=String(env.SUPABASE_URL || '').replace(/\/+$/,'');
    const key=env.SUPABASE_ANON_KEY;
    if (!/^https:\/\//.test(base) || !key) throw error(503,'Admin storage is not configured. Apply the migration and configure Supabase.');
    const result=await fetcher(base+path,{method,headers:{apikey:key,...(token?{Authorization:`Bearer ${token}`} : {}),'Content-Type':'application/json'},
      ...(body!==undefined?{body:JSON.stringify(body)}:{}),redirect:'error',signal:AbortSignal.timeout(15000)});
    const data=await result.json().catch(()=>null);
    if (!result.ok) {
      if (result.status===401 || login) throw error(401,'Sign-in failed or your session expired.');
      const code=data?.code;
      if (code==='42501' || result.status===403) throw error(403,'Administrator access required.');
      if (code==='40001') throw error(409,'This review has changed. Refresh before trying again.');
      if (code==='P0002') throw error(404,'Review not found.');
      if (['22023','23514','23502'].includes(code)) throw error(422,'Correction, verified evidence and a valid deployment target are required. DPO also requires consent and a distinct negative pair.');
      throw error(result.status===429?429:503,result.status===429?'Too many requests. Please try later.':'Admin storage is temporarily unavailable.');
    }
    return data;
  }
  return async function handler(req,res) {
    res.setHeader('Cache-Control','no-store'); res.setHeader('X-Content-Type-Options','nosniff');
    try {
      if (!['GET','POST'].includes(req.method)) {res.setHeader('Allow','GET, POST'); throw error(405,'Method not allowed.');}
      const origin=req.headers?.origin;
      if (origin && new URL(origin).host!==req.headers.host) throw error(403,'Cross-origin requests are not permitted.');
      const action=String(req.query?.action || 'list');
      let body=req.body || {};
      if (Buffer.byteLength(typeof body==='string'?body:JSON.stringify(body))>65536) throw error(413,'Request is too large.');
      if (typeof body==='string') {try {body=JSON.parse(body);} catch {throw error(400,'Invalid JSON.');}}
      if (action==='login') {
        if (req.method!=='POST') throw error(405,'Use POST.');
        if (typeof body.email!=='string' || typeof body.password!=='string' || body.email.length>254 || body.password.length>1000) throw error(400,'Email and password are required.');
        const session=await supabase('/auth/v1/token?grant_type=password',null,{method:'POST',body:{email:body.email,password:body.password},login:true});
        const allowed=await supabase('/rest/v1/rpc/admin_is_reviewer',session.access_token,{method:'POST',body:{}});
        if (allowed!==true) throw error(403,'Administrator access required.');
        return res.status(200).json({access_token:session.access_token,expires_in:session.expires_in,user:{email:session.user?.email}});
      }
      const match=/^Bearer ([A-Za-z0-9._~-]{20,8192})$/.exec(req.headers?.authorization || '');
      if (!match) throw error(401,'Sign in to access feedback administration.');
      const token=match[1];
      await supabase('/auth/v1/user',token);
      if (await supabase('/rest/v1/rpc/admin_is_reviewer',token,{method:'POST',body:{}})!==true) throw error(403,'Administrator access required.');
      if (action==='logout' && req.method==='POST') {await supabase('/auth/v1/logout',token,{method:'POST'}); return res.status(200).json({status:'signed_out'});}
      if (action==='stats' && req.method==='GET') return res.status(200).json(await supabase('/rest/v1/rpc/admin_feedback_stats',token,{method:'POST',body:{}}));
      if (action==='approve-feedback' || action==='reject-feedback') {
        if (req.method!=='POST') throw error(405,'Use POST.');
        if (!/^[0-9a-f-]{36}$/i.test(body.id || '') || !Number.isInteger(body.version) || body.version<1) throw error(400,'Valid review ID and version are required.');
        const data=await supabase('/rest/v1/rpc/admin_review_feedback',token,{method:'POST',body:{p_id:body.id,p_version:body.version,
          p_action:action==='approve-feedback'?'approved':'rejected',p_correction:body.corrected_response || '',p_category:body.error_category || 'format_error',
          p_deployment:body.deployment_type || null,p_urls:body.evidence_urls || [],p_note:body.evidence_note || '',p_verified:body.evidence_verified===true,p_consent:body.dataset_consent===true}});
        return res.status(200).json({review:data,processing:'queued',automatically_trained:false});
      }
      if (!['list','export','jobs'].includes(action)) throw error(404,'Unknown admin action.');
      if (req.method!=='GET') throw error(405,'Use GET.');
      const offset=Number(req.query?.offset || 0);
      if (!Number.isInteger(offset) || offset<0 || offset>1000000) throw error(400,'Invalid page offset.');
      const params=new URLSearchParams({select:'*',order:'created_at.desc,id.desc',limit:action==='export'?'500':'25',offset:String(offset)});
      if (action==='export') {params.set('status','eq.approved');params.set('deployment_type','in.(dpo,both)');}
      else if (action==='list') {
        const status=req.query?.status || 'pending';
        if (!['pending','approved','rejected','all'].includes(status)) throw error(400,'Invalid status.');
        if (status!=='all') params.set('status',`eq.${status}`);
        const category=req.query?.category;
        if (category) {if (!['retrieval_failure','guardrail_overstrictness','format_error'].includes(category)) throw error(400,'Invalid category.');params.set('error_category',`eq.${category}`);}
        const search=String(req.query?.search || '').replace(/[%_*(),.\\]/g,' ').trim().slice(0,120);
        if (search) params.set('user_query',`ilike.*${search}*`);
      }
      const rows=await supabase(`/rest/v1/${action==='jobs'?'feedback_jobs':'feedback_reviews'}?${params}`,token);
      return res.status(200).json({rows,next_offset:rows.length===(action==='export'?500:25)?offset+rows.length:null});
    } catch (failure) {
      return res.status(failure.status || 503).json({detail:failure.status?failure.message:'Admin request could not be completed. Please retry.'});
    }
  };
}
