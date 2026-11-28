// DumpAt.java - create Thumb functions at an explicit address list and decompile them.
// Usage: -postScript DumpAt.java <outfile> <addrlist.txt> [regprobe.txt]
// addrlist lines: "0xADDR [name]"  (ADDR may carry the ARM Thumb bit, bit0)
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.lang.*;
import ghidra.program.model.symbol.*;
import java.io.*;
import java.math.BigInteger;
import java.util.*;

public class DumpAt extends GhidraScript {
    private ProgramContext ctx;
    private Register tmode;

    private Address mk(long a) { return toAddr(a & ~1L); }

    private boolean makeThumbFunction(Address ad) {
        if (tmode != null) {
            try { ctx.setValue(tmode, ad, ad, BigInteger.ONE); } catch (Exception e) { }
        }
        try { disassemble(ad); } catch (Throwable t) { }
        // GhidraScript.disassemble(Address, TaskMonitor)
        Function f = getFunctionAt(ad);
        if (f == null) {
            try { f = createFunction(ad, null); } catch (Throwable t) { }
        }
        return f != null;
    }

    public void run() throws Exception {
        String[] a = getScriptArgs();
        String out = a[0];
        String list = a[1];
        String probe = a.length > 2 ? a[2] : null;
        ctx = currentProgram.getProgramContext();
        if (probe != null) {
            PrintWriter pw = new PrintWriter(new FileWriter(probe));
            for (Register r : currentProgram.getLanguage().getRegisters()) {
                pw.println(r.getName());
            }
            pw.close();
        }
        for (Register r : currentProgram.getLanguage().getRegisters()) {
            if (r.getName().equalsIgnoreCase("TMode") || r.getName().equalsIgnoreCase("TBIT")) tmode = r;
        }
        DecompInterface di = new DecompInterface();
        di.openProgram(currentProgram);
        PrintWriter w = new PrintWriter(new FileWriter(out));
        BufferedReader br = new BufferedReader(new FileReader(list));
        String line;
        while ((line = br.readLine()) != null) {
            line = line.trim();
            if (line.isEmpty() || line.startsWith("#")) continue;
            String[] p = line.split("\\s+");
            long raw;
            try { raw = Long.decode(p[0]); } catch (Exception e) { continue; }
            String tag = p.length > 1 ? p[1] : "";
            Address ad = mk(raw);
            boolean ok = makeThumbFunction(ad);
            Function f = getFunctionAt(ad);
            w.println("/* ===== " + (f != null ? f.getName() : "NOFUNC") + " @ " + ad + "  " + tag + " ===== */");
            if (f != null) {
                DecompileResults r = di.decompileFunction(f, 120, monitor);
                if (r != null && r.decompileCompleted()) w.println(r.getDecompiledFunction().getC());
                else w.println("// decompile failed: " + (r == null ? "null" : r.getErrorMessage()));
            } else {
                w.println("// function creation failed; first bytes: ");
                try {
                    byte[] bs = new byte[16];
                    currentProgram.getMemory().getBytes(ad, bs);
                    StringBuilder sb = new StringBuilder();
                    for (byte b : bs) sb.append(String.format("%02x", b));
                    w.println("// " + sb.toString());
                } catch (Exception e) { w.println("// unreadable"); }
            }
            w.println();
        }
        w.close();
        println("DumpAt: done -> " + out + " (tmode=" + (tmode == null ? "null" : tmode.getName()) + ")");
    }
}
