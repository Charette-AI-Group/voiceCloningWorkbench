// The packaged app's front door: VoiceCloningWorkbench.exe. Compiled by
// tools\buildBundle.py with the C# compiler that ships with Windows' .NET
// Framework, so it needs nothing installed to build or to run.
//
// It starts the app on the private Python beside it,
//
//     python\pythonw.exe -m voiceCloningWorkBench.main [arguments]
//
// and carries what a bare pythonw.exe cannot: the app's icon for Explorer and
// the shortcuts, and its version under Properties > Details (the assembly
// attributes buildBundle writes from appConfig).
//
// It also shuts the app's Python off from the user's own Python setup. Their
// user site folder (PYTHONNOUSERSITE) would be imported ahead of the app's
// packages, and PYTHONHOME or PYTHONPATH would point it at another Python
// altogether. Everything the app starts inherits this, so Install Model's pip
// and the app it starts again do too.
//
// With --selftest it waits for the app and returns its exit code, so the build
// can prove that this launcher, the Python and the app all start.

using System;
using System.Diagnostics;
using System.IO;
using System.Text;
using System.Windows.Forms;

internal static class Launcher
{
    private const string Module = "voiceCloningWorkBench.main";

    [STAThread]
    private static int Main(string[] args)
    {
        string folder = AppDomain.CurrentDomain.BaseDirectory;
        string python = Path.Combine(Path.Combine(folder, "python"), "pythonw.exe");
        if (!File.Exists(python))
        {
            MessageBox.Show(
                "The app's own Python is missing:\n\n" + python +
                "\n\nInstall the app again, or unzip the whole portable folder.",
                "Voice Cloning Workbench", MessageBoxButtons.OK, MessageBoxIcon.Error);
            return 1;
        }

        StringBuilder arguments = new StringBuilder("-m " + Module);
        foreach (string argument in args)
        {
            arguments.Append(' ').Append(Quote(argument));
        }
        ProcessStartInfo start = new ProcessStartInfo(python, arguments.ToString());
        start.UseShellExecute = false;
        start.WorkingDirectory = folder;
        start.EnvironmentVariables["PYTHONNOUSERSITE"] = "1";
        start.EnvironmentVariables.Remove("PYTHONHOME");
        start.EnvironmentVariables.Remove("PYTHONPATH");

        using (Process app = Process.Start(start))
        {
            if (Array.IndexOf(args, "--selftest") < 0)
            {
                return 0;
            }
            app.WaitForExit();
            return app.ExitCode;
        }
    }

    // As the C runtime reads a command line: quotes around anything with a
    // space, a backslash run doubled before a quote, and quotes escaped.
    private static string Quote(string argument)
    {
        if (argument.Length > 0 && argument.IndexOfAny(new[] { ' ', '\t', '"' }) < 0)
        {
            return argument;
        }
        StringBuilder quoted = new StringBuilder("\"");
        int backslashes = 0;
        foreach (char character in argument)
        {
            if (character == '\\')
            {
                backslashes++;
                continue;
            }
            int doubled = character == '"' ? backslashes * 2 + 1 : backslashes;
            quoted.Append('\\', doubled).Append(character);
            backslashes = 0;
        }
        return quoted.Append('\\', backslashes * 2).Append('"').ToString();
    }
}
