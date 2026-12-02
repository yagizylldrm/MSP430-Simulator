// DSS (Rhino) betigi: her is icin .out yukle, reset, halt adresine breakpoint, calistir, register + RAM oku.
// Kullanim: dss.sh run_hw.js <ccxml> <jobs.json> <results.json>
importPackage(Packages.com.ti.debug.engine.scripting)
importPackage(Packages.com.ti.ccstudio.scripting.environment)
importPackage(Packages.java.lang)
importPackage(Packages.java.io)

function readFile(p) {
    var r = new BufferedReader(new FileReader(p)), s = "", l
    while ((l = r.readLine()) != null) s += l + "\n"
    r.close()
    return s
}

var script = ScriptingEnvironment.instance()
script.traceSetConsoleLevel(TraceLevel.OFF)
script.setScriptTimeout(30000)
var jobs = eval("(" + readFile(arguments[1]) + ")")
var server = script.getServer("DebugServer.1")
server.setConfig(arguments[0])
var s = server.openSession(".*")
s.target.connect()
var REGS = ["PC", "SP", "SR", "R4", "R5", "R6", "R7", "R8", "R9", "R10", "R11", "R12", "R13", "R14", "R15"]
var out = []
for (var j = 0; j < jobs.length; j++) {
    var job = jobs[j], rec = '"' + job.name + '": {'
    try {
        s.memory.loadProgram(job.out)
        s.breakpoint.removeAll()
        s.target.reset()
        s.breakpoint.add(job.halt)
        s.target.run()
        var regs = []
        for (var i = 0; i < REGS.length; i++)
            regs.push('"' + REGS[i] + '": ' + s.memory.readRegister(REGS[i]))
        var n = job.ram[1] - job.ram[0]
        var d = s.memory.readData(Memory.Page.PROGRAM, job.ram[0], 8, n, false)
        var b = []
        for (var i = 0; i < n; i++) b.push(d[i] & 0xFF)
        rec += '"regs": {' + regs.join(", ") + '}, "ram": [' + b.join(",") + ']}'
        print("ok " + job.name)
    } catch (e) {
        rec += '"error": "' + String(e).replace(/"/g, "'").replace(/\n/g, " ") + '"}'
        print("ERR " + job.name + ": " + e)
    }
    out.push(rec)
}
s.breakpoint.removeAll()
s.target.disconnect()
server.stop()
var w = new FileWriter(arguments[2])
w.write("{" + out.join(",\n") + "}\n")
w.close()
