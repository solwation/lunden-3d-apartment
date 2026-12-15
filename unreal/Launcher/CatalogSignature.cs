using Microsoft.Win32.SafeHandles;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Security.Cryptography.X509Certificates;

namespace Lunden.Launcher;

// Windows catalogs are re-signed by Microsoft whenever Windows or Defender updates them (#3131):
// wd_mpextdeps.cat, which lists DirectML.dll, moved from a "Microsoft Windows Publisher" leaf under
// Windows Production PCA 2011 to a "Microsoft Windows" leaf under Windows Production PCA 2023.
// The member's bytes are pinned by full SHA-256 in the compiled inventory and the signed manifest,
// so the catalog only has to prove that Windows itself vouches for them: either the reviewed leaf
// (the inventory's fingerprint) or any leaf with the Windows System Component Verification usage
// under a pinned Microsoft root, in a chain WinVerifyTrust has already validated.
internal static class CatalogSignature
{
    const uint CatalogChoice = 2; // WTD_CHOICE_CATALOG
    internal const string WindowsComponent = "1.3.6.1.4.1.311.10.3.6"; // Windows System Component Verification
    // Microsoft Root Certificate Authority 2010 (Windows Production PCA 2011/2023) and 2011, SHA-256 of the certificate.
    internal static readonly string[] MicrosoftRoots = [
        "DF545BF919A2439C36983B54CDFC903DFA4F37D3996D8D84B4C31EEC6F3C163E",
        "847DF6A78497943F27FC72EB93F9A637320A02B561D0A91B09E87A7807ED7C61"
    ];
    const int MaxChainLength = 8;

    internal static void Verify(string path, string expectedLeafSha256)
    {
        if (!OperatingSystem.IsWindows())
            throw new PlatformNotSupportedException("Verifiering av Windows-katalogsignaturer kräver Windows.");
        Authenticode.RequireSha256(expectedLeafSha256);
        string fullPath = Path.GetFullPath(path);
        using var file = File.Open(fullPath, FileMode.Open, FileAccess.Read, FileShare.Read);
        // Some installed Windows catalogs (including wd_mpextdeps.cat for DirectML) use
        // a SHA-1 member tag. StockRuntime independently pins the full file with SHA-256.
        if (VerifyMember(fullPath, file.SafeFileHandle, expectedLeafSha256, "SHA256", 32) ||
            VerifyMember(fullPath, file.SafeFileHandle, expectedLeafSha256, "SHA1", 20))
            return;
        throw new InvalidDataException($"Ingen betrodd installerad katalog med förväntad utgivare för {Path.GetFileName(path)}.");
    }

    // The chain Windows built and trusted for the catalog's signature: the signing leaf first, the root last.
    internal static void CheckSigner(IReadOnlyList<X509Certificate2> chain, string expectedLeafSha256, string path)
    {
        Authenticode.RequireSha256(expectedLeafSha256);
        string file = Path.GetFileName(path);
        if (chain.Count == 0)
            throw new InvalidDataException($"Katalogen för {file} saknar utgivarcertifikat.");
        var leaf = chain[0];
        if (leaf.GetCertHashString(HashAlgorithmName.SHA256).Equals(expectedLeafSha256, StringComparison.OrdinalIgnoreCase))
            return; // the reviewed leaf from the inventory
        if (chain.Count < 2 || chain.Count > MaxChainLength)
            throw new InvalidDataException($"Katalogen för {file} har en ofullständig certifikatkedja.");
        for (int i = 0; i + 1 < chain.Count; i++) {
            if (!chain[i].IssuerName.RawData.AsSpan().SequenceEqual(chain[i + 1].SubjectName.RawData))
                throw new InvalidDataException($"Katalogen för {file} har en bruten certifikatkedja.");
        }
        var root = chain[^1];
        string rootHash = root.GetCertHashString(HashAlgorithmName.SHA256);
        if (!root.SubjectName.RawData.AsSpan().SequenceEqual(root.IssuerName.RawData) ||
            !MicrosoftRoots.Any(pin => pin.Equals(rootHash, StringComparison.OrdinalIgnoreCase)))
            throw new InvalidDataException($"Katalogen för {file} är inte utfärdad under Microsofts rotutfärdare.");
        bool component = leaf.Extensions.OfType<X509EnhancedKeyUsageExtension>()
            .SelectMany(extension => extension.EnhancedKeyUsages.Cast<Oid>()).Any(oid => oid.Value == WindowsComponent);
        if (!component)
            throw new InvalidDataException($"Katalogen för {file} är inte signerad som en Windows-komponent.");
    }

    static bool VerifyMember(string path, SafeFileHandle file, string signer, string algorithm, int hashSize)
    {
        if (!CryptCATAdminAcquireContext2(out var admin, IntPtr.Zero, algorithm, IntPtr.Zero, 0))
            return false;
        IntPtr catalog = IntPtr.Zero;
        try {
            byte[] hash = new byte[hashSize];
            uint length = (uint)hash.Length;
            if (!CryptCATAdminCalcHashFromFileHandle2(admin, file, ref length, hash, 0) || length != hash.Length)
                return false;

            string member = Convert.ToHexString(hash);
            while ((catalog = CryptCATAdminEnumCatalogFromHash(admin, hash, length, 0, ref catalog)) != IntPtr.Zero) {
                var info = new CatalogInfo { Size = (uint)Marshal.SizeOf<CatalogInfo>() };
                if (!CryptCATCatalogInfoFromContext(catalog, ref info, 0)) continue;
                // WinVerifyTrust verifies the actual member using its open handle and the
                // catalog's named tag. It obtains its own hash with the same admin context.
                var subject = new TrustCatalogInfo {
                    Size = (uint)Marshal.SizeOf<TrustCatalogInfo>(), CatalogPath = info.Path,
                    MemberTag = member, MemberPath = path, MemberFile = file.DangerousGetHandle(), Admin = admin
                };
                try {
                    Authenticode.VerifyTrust(path, CatalogChoice, subject, (chain, _) => CheckSigner(chain, signer, path));
                    return true;
                } catch (InvalidDataException) {
                    // A member can occur in several catalogs with different signers.
                }
            }
            return false;
        } finally {
            // EnumCatalogFromHash releases the previous context when advancing.
            if (catalog != IntPtr.Zero) CryptCATAdminReleaseCatalogContext(admin, catalog, 0);
            CryptCATAdminReleaseContext(admin, 0);
        }
    }

    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
    struct CatalogInfo
    {
        public uint Size;
        [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 260)] public string Path;
    }

    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
    struct TrustCatalogInfo
    {
        public uint Size, Version;
        [MarshalAs(UnmanagedType.LPWStr)] public string CatalogPath, MemberTag, MemberPath;
        public IntPtr MemberFile, CalculatedHash;
        public uint HashSize;
        public IntPtr CatalogContext, Admin;
    }

    [DllImport("wintrust.dll", CharSet = CharSet.Unicode, ExactSpelling = true)]
    [DefaultDllImportSearchPaths(DllImportSearchPath.System32)]
    static extern bool CryptCATAdminAcquireContext2(out IntPtr admin, IntPtr subsystem, string algorithm, IntPtr policy, uint flags);

    [DllImport("wintrust.dll", ExactSpelling = true)]
    [DefaultDllImportSearchPaths(DllImportSearchPath.System32)]
    static extern bool CryptCATAdminCalcHashFromFileHandle2(IntPtr admin, SafeFileHandle file, ref uint size, [Out] byte[] hash, uint flags);

    [DllImport("wintrust.dll", ExactSpelling = true)]
    [DefaultDllImportSearchPaths(DllImportSearchPath.System32)]
    static extern IntPtr CryptCATAdminEnumCatalogFromHash(IntPtr admin, byte[] hash, uint size, uint flags, ref IntPtr previous);

    [DllImport("wintrust.dll", ExactSpelling = true)]
    [DefaultDllImportSearchPaths(DllImportSearchPath.System32)]
    static extern bool CryptCATCatalogInfoFromContext(IntPtr catalog, ref CatalogInfo info, uint flags);

    [DllImport("wintrust.dll", ExactSpelling = true)]
    [DefaultDllImportSearchPaths(DllImportSearchPath.System32)]
    static extern bool CryptCATAdminReleaseCatalogContext(IntPtr admin, IntPtr catalog, uint flags);

    [DllImport("wintrust.dll", ExactSpelling = true)]
    [DefaultDllImportSearchPaths(DllImportSearchPath.System32)]
    static extern bool CryptCATAdminReleaseContext(IntPtr admin, uint flags);
}
