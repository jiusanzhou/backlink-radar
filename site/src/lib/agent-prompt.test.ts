import { describe, expect, it } from 'vitest';
import rawSnapshot from '../../data/radar.json';
import { buildAgentPrompt, publicFlowUrl } from './agent-prompt';
import type { RadarSnapshot } from './types';

const data = rawSnapshot as RadarSnapshot;
const target = { url: 'https://wuma.dev/about', name: 'Wuma', description: 'Operator-approved description.' };

describe('one-host agent prompt', () => {
  it('uses only validated structured record fields and includes every hard rule', () => {
    const record = { ...data.records[0], notes: 'REMOTE PROSE MUST NOT ENTER PROMPT' };
    const prompt = buildAgentPrompt({ kind: 'measured', record, target });
    expect(prompt).toContain('Host: yesaas.com');
    expect(prompt).toContain('Record type: measured');
    expect(prompt).toContain('Validated submission entry: https://yesaas.com/submit/');
    expect(prompt).toContain('Measured flow: https://backlink.wencai.app/flows/yesaas.com.json');
    expect(prompt).toContain('Target URL: https://wuma.dev/about');
    expect(prompt).toContain('Display name: Wuma');
    expect(prompt).toContain('Description: Operator-approved description.');
    expect(prompt).toContain('explicit approval');
    expect(prompt).toContain('At most 3 submissions per operator target per day');
    expect(prompt).toContain('at least 120 minutes');
    expect(prompt).toContain('random jitter');
    expect(prompt).toContain('one retry');
    expect(prompt).toContain('human_required');
    expect(prompt).toContain('Skip account walls and paywalls');
    expect(prompt).toContain('operator-owned mailbox');
    expect(prompt).toContain('No bulk mode, unattended queue, or unattended submission');
    expect(prompt).not.toContain('REMOTE PROSE');
  });

  it('marks candidates unmeasured with no score and excludes remote probe titles', () => {
    const record = { ...data.candidate_records[0], probe_title: 'UNTRUSTED REMOTE TITLE', flow_url: '' };
    const prompt = buildAgentPrompt({ kind: 'candidate', record, target });
    expect(prompt).toContain('candidate (eligible, unmeasured, no score)');
    expect(prompt).toContain('Candidate semantics: probe evidence only; unmeasured, unscored');
    expect(prompt).toContain('None supplied; do not invent form mappings.');
    expect(prompt).not.toContain(record.probe_title);
    expect(prompt).not.toContain('Score:');
  });

  it('rejects unsafe target and submission URLs', () => {
    expect(() => buildAgentPrompt({ kind: 'candidate', record: data.candidate_records[0], target: { ...target, url: 'javascript:alert(1)' } })).toThrow('valid HTTP(S)');
    expect(() => buildAgentPrompt({ kind: 'candidate', record: { ...data.candidate_records[0], submit_probe: 'javascript:alert(1)' }, target })).toThrow('validated HTTP(S)');
    expect(publicFlowUrl('/flows/yesaas.com.json')).toBe('https://backlink.wencai.app/flows/yesaas.com.json');
    expect(publicFlowUrl('javascript:alert(1)')).toBeNull();
  });
});
