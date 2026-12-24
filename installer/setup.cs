using System;
using System.Diagnostics;
using System.IO;
using System.Windows.Forms;

internal static class Setup
{
    [STAThread]
    private static void Main()
    {
        try
        {
            string dir = AppDomain.CurrentDomain.BaseDirectory;
            string script = Path.Combine(dir, "install.bat");
            File.WriteAllText(@"C:\qsm_setup_debug.txt",
                "dir=" + dir + "\r\nscript=" + script + "\r\nexists=" + File.Exists(script));
            var info = new ProcessStartInfo(Environment.GetEnvironmentVariable("COMSPEC") ?? "cmd.exe",
                "/c \"" + script + "\"")
            {
                WorkingDirectory = dir,
                UseShellExecute = false,
                CreateNoWindow = true,
                WindowStyle = ProcessWindowStyle.Hidden
            };
            Process.Start(info);
        }
        catch (Exception ex)
        {
            MessageBox.Show("安装器启动失败：\n" + ex.Message, "秦时明月小助手",
                MessageBoxButtons.OK, MessageBoxIcon.Error);
        }
    }
}
