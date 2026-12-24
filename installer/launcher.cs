using System;
using System.Diagnostics;
using System.IO;
using System.Windows.Forms;

internal static class Launcher
{
    [STAThread]
    private static void Main()
    {
        try
        {
            string app = AppDomain.CurrentDomain.BaseDirectory;
            string electron = @"C:\Users\Public\QinsmoonAssistant\electron\electron.exe";
            string main = Path.Combine(app, "desktop_app", "main.js");
            if (!File.Exists(electron))
            {
                MessageBox.Show("Electron runtime not found:\n" + electron, "秦时明月小助手",
                    MessageBoxButtons.OK, MessageBoxIcon.Error);
                return;
            }
            if (!File.Exists(main))
            {
                MessageBox.Show("Application file not found:\n" + main, "秦时明月小助手",
                    MessageBoxButtons.OK, MessageBoxIcon.Error);
                return;
            }
            var info = new ProcessStartInfo(electron, "\"" + main + "\"")
            {
                WorkingDirectory = app,
                UseShellExecute = false
            };
            info.EnvironmentVariables.Remove("ELECTRON_RUN_AS_NODE");
            Process.Start(info);
        }
        catch (Exception ex)
        {
            MessageBox.Show("启动失败：\n" + ex.Message, "秦时明月小助手",
                MessageBoxButtons.OK, MessageBoxIcon.Error);
        }
    }
}
