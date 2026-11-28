import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.symbol.*;
import ghidra.program.model.scalar.Scalar;
import java.io.*;
import java.util.*;

public class FindRefs extends GhidraScript {
    PrintWriter out;
    DecompInterface ifc;

    void decompile(Function f, String tag) {
        if (f == null) { out.println("---- " + tag + ": null function"); return; }
        out.println("\n########## DECOMP " + tag + " " + f.getName() + " @ " + f.getEntryPoint() + " ##########");
        try {
            DecompileResults r = ifc.decompileFunction(f, 120, monitor);
            if (r != null && r.decompileCompleted() && r.getDecompiledFunction() != null)
                out.println(r.getDecompiledFunction().getC());
            else
                out.println("(decompile failed)");
        } catch (Exception e) { out.println("(decompile exception " + e + ")"); }
    }

    void refs(long addr) {
        Address a = toAddr(addr);
        out.println("\n== refs to 0x" + Long.toHexString(addr) + " ==");
        ReferenceManager rm = currentProgram.getReferenceManager();
        for (Reference r : rm.getReferencesTo(a)) {
            String from = r.getFromAddress().toString();
            Function cf = currentProgram.getFunctionManager().getFunctionContaining(r.getFromAddress());
            String fname = cf == null ? "?" : cf.getName() + "@" + cf.getEntryPoint();
            out.println("  " + r.getReferenceType() + " from " + from + " in " + fname);
        }
    }

    public void run() throws Exception {
        String[] args = getScriptArgs();
        String path = args.length > 0 ? args[0] : "/home/shibbityshwab/vendorap/refs.txt";
        out = new PrintWriter(new FileWriter(path));
        ifc = new DecompInterface();
        ifc.toggleCCode(true);
        ifc.toggleSyntaxTree(true);
        ifc.openProgram(currentProgram);

        FunctionManager fm = currentProgram.getFunctionManager();
        long[] probes = {0x989F4L, 0x84164L, 0x840B4L, 0x974C0L, 0x9832CL, 0x974F8L};
        for (long p : probes) {
            Function f = fm.getFunctionContaining(toAddr(p));
            out.println("containing 0x" + Long.toHexString(p) + " -> " +
                (f == null ? "null" : f.getName() + " @ " + f.getEntryPoint()));
        }

        Function f4744 = fm.getFunctionAt(toAddr(0xF4744L));
        out.println("F4744 function: " + (f4744 == null ? "null" : f4744.getName() + " @ " + f4744.getEntryPoint()));
        refs(0xF4744L);
        refs(0xB073AL);
        refs(0x1067260L);
        refs(0x1067264L);

        // decompile the second-caller enclosing function + its callers + f4744
        Function second = fm.getFunctionContaining(toAddr(0x989F4L));
        decompile(second, "second-caller-enclosing");
        decompile(f4744, "admission-apply");
        if (second != null) {
            out.println("\n== callers of second-caller enclosing function ==");
            for (Reference r : currentProgram.getReferenceManager().getReferencesTo(second.getEntryPoint())) {
                Function cf = fm.getFunctionContaining(r.getFromAddress());
                out.println("  " + r.getReferenceType() + " from " + r.getFromAddress() +
                    " in " + (cf == null ? "?" : cf.getName() + " @" + cf.getEntryPoint()));
            }
        }
        // also decompile Table B candidates near the second caller
        long[] cands = {0x9832CL, 0x974F8L, 0x974C0L, 0x96224L};
        for (long c : cands) {
            Function f = fm.getFunctionContaining(toAddr(c));
            if (f != null) decompile(f, "cand-" + Long.toHexString(c));
        }
        out.close();
    }
}
