// DumpAt.java - force-create functions at given addresses, decompile them, and list
// the references to each entry. Used for firmware CAs that auto-analysis missed
// because they are reached only through dispatch tables (the RX path CAs).
// Usage: -postScript DumpAt.java <outfile> <hexca>[,<hexca>...]
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.address.Address;
import ghidra.program.model.listing.*;
import ghidra.program.model.symbol.*;
import ghidra.program.model.lang.Register;
import java.io.*;
import java.math.BigInteger;

public class DumpAt extends GhidraScript {
    private void xrefs(PrintWriter w, Address a) {
        w.println("/* refs to " + a + " */");
        for (Reference r : getReferencesTo(a)) {
            w.println("    " + r.getReferenceType() + " from " + r.getFromAddress());
        }
    }

    private Function ensureFunc(Address a) {
        Function f = getFunctionAt(a);
        if (f != null) return f;
        // Thumb: set TMode for the block then disassemble + create
        try {
            Register tmode = currentProgram.getRegister("TMode");
            if (tmode != null) {
                currentProgram.getProgramContext().setRegisterValue(
                    a, a.add(4), tmode, BigInteger.ONE);
            }
        } catch (Exception e) { println("TMode set failed: " + e); }
        disassemble(a);
        f = createFunction(a, null);
        if (f == null) f = getFunctionAt(a);
        return f;
    }

    public void run() throws Exception {
        String[] args = getScriptArgs();
        String out = args[0];
        String[] list = args[1].split(",");
        DecompInterface di = new DecompInterface();
        di.openProgram(currentProgram);
        PrintWriter w = new PrintWriter(new FileWriter(out));
        for (String s : list) {
            String h = s.trim();
            if (h.isEmpty()) continue;
            long v = Long.parseLong(h.replace("0x", ""), 16);
            Address a = toAddr(v & ~1L); // entries are CA|1 (Thumb bit)
            Function f = ensureFunc(a);
            w.println("/* ===== FORCED " + h + " -> " + a + " ===== */");
            xrefs(w, a);
            if (f == null) {
                w.println("// no function at " + a);
                w.println();
                continue;
            }
            w.println("/* ===== " + f.getName() + " @ " + f.getEntryPoint() + " ===== */");
            DecompileResults r = di.decompileFunction(f, 120, monitor);
            if (r != null && r.decompileCompleted()) {
                w.println(r.getDecompiledFunction().getC());
            } else {
                w.println("// decompile failed: " + (r == null ? "null" : r.getErrorMessage()));
            }
            w.println();
        }
        w.close();
        println("DumpAt: wrote " + out);
    }
}
