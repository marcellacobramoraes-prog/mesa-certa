// Valida os fluxos com as próprias funções do n8n (rode de uma pasta onde o pacote n8n esteja instalado)
const fs = require('fs');
const path = require('path');
const { NodeHelpers } = require('n8n-workflow');
const base = 'n8n-nodes-base/dist/nodes/';
const mapa = {
  'n8n-nodes-base.formTrigger': ['Form/FormTrigger.node.js', 'FormTrigger'],
  'n8n-nodes-base.form': ['Form/Form.node.js', 'Form'],
  'n8n-nodes-base.googleSheets': ['Google/Sheet/GoogleSheets.node.js', 'GoogleSheets'],
  'n8n-nodes-base.code': ['Code/Code.node.js', 'Code'],
  'n8n-nodes-base.httpRequest': ['HttpRequest/HttpRequest.node.js', 'HttpRequest'],
  'n8n-nodes-base.webhook': ['Webhook/Webhook.node.js', 'Webhook'],
  'n8n-nodes-base.respondToWebhook': ['RespondToWebhook/RespondToWebhook.node.js', 'RespondToWebhook'],
  'n8n-nodes-base.if': ['If/If.node.js', 'If'],
};
const pasta = process.argv[2];
let problemas = 0;
for (const arq of fs.readdirSync(pasta).filter(f => f.endsWith('.json')).sort()) {
  const wf = JSON.parse(fs.readFileSync(path.join(pasta, arq), 'utf8'));
  console.log(`\n### ${arq} (${wf.name})`);
  const nomes = new Set(wf.nodes.map(n => n.name));
  for (const [orig, c] of Object.entries(wf.connections)) {
    if (!nomes.has(orig)) { console.log('  conexão de nó inexistente:', orig); problemas++; }
    for (const saida of c.main) for (const d of saida) if (!nomes.has(d.node)) { console.log('  conexão para nó inexistente:', d.node); problemas++; }
  }
  for (const node of wf.nodes) {
    const [p, cls] = mapa[node.type];
    const inst = new (require(base + p)[cls])();
    let desc;
    if (inst.nodeVersions) {
      if (!inst.nodeVersions[node.typeVersion]) { console.log(`  ${node.name}: versão ${node.typeVersion} não existe`); problemas++; continue; }
      desc = inst.nodeVersions[node.typeVersion].description;
    } else {
      desc = inst.description;
      const vs = Array.isArray(desc.version) ? desc.version : [desc.version];
      if (!vs.includes(node.typeVersion)) { console.log(`  ${node.name}: versão ${node.typeVersion} não existe (${vs})`); problemas++; continue; }
    }
    const params = NodeHelpers.getNodeParameters(desc.properties, node.parameters, true, false, node, desc);
    const n2 = { ...node, parameters: params };
    const issues = NodeHelpers.getNodeParametersIssues(desc.properties, n2, desc);
    // parâmetros que escrevemos mas o n8n não reconhece
    const conhecidos = new Set(desc.properties.map(x => x.name));
    const desconhecidos = Object.keys(node.parameters).filter(k => !conhecidos.has(k));
    const msg = [];
    if (issues && issues.parameters) msg.push('issues: ' + JSON.stringify(issues.parameters));
    if (desconhecidos.length) msg.push('parâmetros desconhecidos: ' + desconhecidos.join(', '));
    console.log(`  ${msg.length ? 'ATENÇÃO' : 'ok     '} ${node.name} [${node.type.split('.')[1]} v${node.typeVersion}] ${msg.join(' | ')}`);
    if (msg.length) problemas++;
  }
}
console.log(`\n${problemas} problema(s)`);
