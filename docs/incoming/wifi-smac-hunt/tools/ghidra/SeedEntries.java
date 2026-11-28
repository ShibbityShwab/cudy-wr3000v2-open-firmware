// SeedEntries.java - read <addr> <t|a> lines and create a function at each on a raw base-0 image.
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.lang.*;
import java.io.*;
import java.math.BigInteger;

public class SeedEntries extends GhidraScript {
    public void run() throws Exception {
        String listPath = getScriptArgs()[0];
        AddressSpace sp = currentProgram.getAddressFactory().getDefaultAddressSpace();
        ProgramContext ctx = currentProgram.getProgramContext();
        Register tmode = currentProgram.getRegister("TMode");
        Listing lst = currentProgram.getListing();
        int made = 0, failed = 0;
        BufferedReader br = new BufferedReader(new FileReader(listPath));
        String line;
        while ((line = br.readLine()) != null) {
            line = line.trim();
            if (line.isEmpty()) continue;
            String[] p = line.split("\\s+");
            long a;
            try { a = Long.parseLong(p[0].replace("0x", ""), 16); } catch (Exception e) { continue; }
            boolean thumb = p.length > 1 && p[1].startsWith("t");
            Address ea = sp.getAddress(a);
            try {
                ctx.setValue(tmode, ea, ea.add(1), BigInteger.valueOf(thumb ? 1 : 0));
                disassemble(ea);
            } catch (Exception e) { }
            try {
                if (getFunctionAt(ea) == null) { createFunction(ea, null); made++; }
            } catch (Exception e) { failed++; }
        }
        br.close();
        println("SeedEntries: created=" + made + " failed=" + failed);
    }
}
