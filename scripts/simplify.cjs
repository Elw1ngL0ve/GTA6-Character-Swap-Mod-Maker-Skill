// Read only the generated binary mesh. Run a trusted local meshoptimizer build.
const fs = require('node:fs');
const [modulePath, input, output, ...limits] = process.argv.slice(2);
const {MeshoptSimplifier: s} = require(modulePath);
s.ready.then(() => {
    const b = fs.readFileSync(input);
    const n = b.readUInt32LE(0), m = b.readUInt32LE(4);
    const pos = new Float32Array(b.buffer,b.byteOffset+8,n*3);
    const attributes = new Float32Array(b.buffer,b.byteOffset+8+n*12,n*8);
    const faces = new Uint32Array(b.buffer,b.byteOffset+8+n*44,m*3);
    for (const [level, limit] of limits.entries()) {
        const target = Number(limit);
        const idx = (m <= target) ? faces : s.simplifyWithAttributes(
            faces,pos,3,attributes,8,[.013,.013,.013,.055,.055,.03,.03,.03],
            null,target*3,1,['Prune'])[0];
        fs.writeFileSync(output+level,idx,{flag:'wx'});
    }
}).catch(err => { console.error(err); process.exitCode=1; });
