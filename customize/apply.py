"""Turns a Filee source tree into DoiFile. Fails loudly if Filee's code no longer matches."""
import json
import pathlib
import re
import sys

root = pathlib.Path(sys.argv[1])
REPO = "DoleH2/doifile"


def sub(path, pattern, new, count=1):
    file = root / path
    text = file.read_text(encoding="utf-8-sig")
    text, found = re.subn(pattern, lambda m: new, text)
    if found != count:
        sys.exit(f"{path}: expected {count} match(es) of {pattern!r}, found {found}")
    file.write_text(text, encoding="utf-8")


# The updater reads releases from this repository. Our builds are unsigned: checksum only.
props = "Directory.Build.props"
sub(props, r"<FileeRepositoryUrl>.*?</FileeRepositoryUrl>",
    f"<FileeRepositoryUrl>https://github.com/{REPO}</FileeRepositoryUrl>")
for name in ("FileeUpdatePublicKey", "FileeExpectedPublisher", "FileeExpectedIssuer"):
    sub(props, rf"<{name}>.*?</{name}>", f"<{name}></{name}>")

# Vietnamese by default.
sub("src/Filee.Core/Settings/AppSettings.cs",
    r'public string Language \{ get; set; \} = "auto";',
    'public string Language { get; set; } = "vi";')

# "Download from the website" goes to our releases.
sub("src/Filee.App/Services/UpdateService.cs",
    r'public const string WebsiteUrl = "https://filee\.sh/";',
    f'public const string WebsiteUrl = "https://github.com/{REPO}/releases/latest";')

# Name shown in the Vietnamese interface and on the About page.
vi = root / "src/Filee.App/Assets/i18n/vi.json"
text = vi.read_text(encoding="utf-8-sig")
text = text.replace("filee.sh", f"github.com/{REPO}")
text = re.sub(r"\bFilee\b", "ĐổiFile", text)
json.loads(text)
vi.write_text(text, encoding="utf-8")
sub("src/Filee.App/Views/Pages/AboutPage.axaml", r'Text="Filee" FontSize="24"', 'Text="ĐổiFile" FontSize="24"')

# "Check now" also says when Filee has a newer release that is not packaged here yet.
page = "src/Filee.App/ViewModels/Pages/AboutPageViewModel.cs"
sub(page, r"ShowUpdateState\(newer, afterCheck: true\);",
    """ShowUpdateState(newer, afterCheck: true);
        if (newer is null && await UpstreamNewerAsync() is { } upstream)
            UpdateStatus = $"Filee {upstream} đã ra, bản ĐổiFile đang được đóng gói. Hãy thử lại sau.";""")
sub(page, r"    public string Notices \{ get; \} = ReadNotices\(\);",
    """    private static async Task<string?> UpstreamNewerAsync()
    {
        try
        {
            using var http = new System.Net.Http.HttpClient { Timeout = TimeSpan.FromSeconds(20) };
            http.DefaultRequestHeaders.UserAgent.ParseAdd("DoiFile");
            var body = await http.GetStringAsync("https://api.github.com/repos/KnifeLemon/Filee/releases/latest");
            using var json = System.Text.Json.JsonDocument.Parse(body);
            var tag = json.RootElement.GetProperty("tag_name").GetString();
            return tag is not null && UpdateService.IsNewer(tag, UpdateService.CurrentVersion) ? tag.TrimStart('v') : null;
        }
        catch (Exception ex) when (ex is System.Net.Http.HttpRequestException or TaskCanceledException
                                       or System.Text.Json.JsonException)
        {
            return null;
        }
    }

    public string Notices { get; } = ReadNotices();""")
print("DoiFile changes applied")
