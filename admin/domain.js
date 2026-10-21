export const CATEGORIES = {
  retrieval_failure: 'Retrieval failure',
  guardrail_overstrictness: 'Over-strict guardrail',
  format_error: 'Language & formatting',
};
export const TARGETS = {rag_hotfix:'RAG hot-fix',dpo:'DPO dataset',both:'RAG + DPO dataset'};
export function categorizeFeedback(comment = '', answer = '') {
  const text = `${comment} ${answer}`.toLowerCase();
  if (/(tiada maklumat|tidak dapat|cannot answer|refus|abstain|over.?strict)/u.test(text)) return 'guardrail_overstrictness';
  if (/(sumber|source|retriev|passage|rujukan|missing document)/u.test(text)) return 'retrieval_failure';
  return 'format_error';
}
export function dpoRecords(reviews) {
  const rows = []; const seen = new Set(); const excluded = {};
  for (const review of reviews) {
    let reason = null;
    if (review.status !== 'approved') reason = 'not_approved';
    else if (!['dpo','both'].includes(review.deployment_type)) reason = 'not_dpo';
    else if (!review.evidence_verified || !review.reviewed_by || !review.evidence_urls?.length) reason = 'unverified';
    else if (!review.dataset_consent) reason = 'no_consent';
    else if (review.rating !== -1) reason = 'not_negative';
    const row = {prompt:String(review.user_query || '').trim(),chosen:String(review.corrected_response || '').trim(),rejected:String(review.original_response || '').trim()};
    if (!reason && (!row.prompt || !row.chosen || !row.rejected || row.chosen === row.rejected)) reason = 'invalid_pair';
    const key = JSON.stringify(row);
    if (!reason && seen.has(key)) reason = 'duplicate';
    if (reason) { excluded[reason] = (excluded[reason] || 0) + 1; continue; }
    seen.add(key); rows.push(row);
  }
  return {rows, excluded};
}
export function exportDPO(reviews, format = 'jsonl') {
  if (!['json','jsonl'].includes(format)) throw new Error('Choose JSON or JSONL.');
  const {rows,excluded} = dpoRecords(reviews);
  return {count:rows.length,excluded,content:format === 'json' ? JSON.stringify(rows,null,2) : rows.map(row=>JSON.stringify(row)).join('\n')+(rows.length?'\n':'')};
}
