using System.Security.Cryptography;
using System.Security.Cryptography.X509Certificates;
using Xunit;

namespace Lunden.Launcher.Tests;

// #3131: Microsoft re-signs installed Windows catalogs; the DirectML catalog check must survive that
// without accepting a catalog that Windows' own component signing does not vouch for.
public sealed class CatalogSignatureTests
{
    const string DirectML = "Engine/Binaries/Win64/DML/x64/DirectML.dll";
    // The reviewed leaf in the inventory: "Microsoft Windows Publisher" under Windows Production PCA 2011.
    const string OldLeaf = "27FF1E764E0C7F97F14A9264024BCECE3124CE9E38836F2BFBAEA755292CBC38";
    const string NewLeaf = "4378D84D06604B18D6B5F0BBFEB11C5072E8774976CF59395A80A64A4835D041";

    static X509Certificate2[] Chains(int first, int count)
    {
        var all = new X509Certificate2Collection();
        all.ImportFromPemFile(Path.Combine(AppContext.BaseDirectory, "Fixtures", "windows-catalog-chains.pem"));
        return all.Skip(first).Take(count).ToArray();
    }

    static X509Certificate2[] Windows2023 => Chains(0, 3);   // Microsoft Windows → Windows Production PCA 2023 → Root 2010
    static X509Certificate2[] MicrosoftProduct => Chains(3, 3); // .NET → Microsoft Code Signing PCA 2024 → Root 2011

    static void Rejected(IReadOnlyList<X509Certificate2> chain, string message, string pin = OldLeaf) =>
        Assert.Contains(message, Assert.Throws<InvalidDataException>(() => CatalogSignature.CheckSigner(chain, pin, DirectML)).Message);

    [Fact]
    public void TheInventoryStillNamesTheReviewedLeaf()
    {
        var vendor = StockRuntime.Inventory[DirectML];
        Assert.Equal("Catalog", vendor.Type);
        Assert.Equal(OldLeaf, vendor.Fingerprint);
    }

    [Fact]
    public void TheReSignedWindowsCatalogIsAcceptedWithTheOldInventory()
    {
        var chain = Windows2023;
        Assert.Equal(NewLeaf, chain[0].GetCertHashString(HashAlgorithmName.SHA256));
        Assert.Equal(CatalogSignature.MicrosoftRoots[0], chain[^1].GetCertHashString(HashAlgorithmName.SHA256));
        CatalogSignature.CheckSigner(chain, OldLeaf, DirectML);
    }

    [Fact]
    public void TheReviewedLeafRemainsAcceptedByItsExactPin()
    {
        // The real 27FF… certificate no longer exists on this machine (#3131), so the old leaf is represented by
        // any leaf whose SHA-256 is the inventory pin: that path does not depend on its root or usages.
        var chain = Windows2023;
        CatalogSignature.CheckSigner(chain, NewLeaf.ToLowerInvariant(), DirectML);
        using var key = ECDsa.Create(ECCurve.NamedCurves.nistP256);
        using var pinned = new CertificateRequest("CN=Microsoft Windows Publisher", key, HashAlgorithmName.SHA256)
            .CreateSelfSigned(DateTimeOffset.UtcNow.AddDays(-1), DateTimeOffset.UtcNow.AddYears(1));
        CatalogSignature.CheckSigner([pinned], pinned.GetCertHashString(HashAlgorithmName.SHA256), DirectML);
        Rejected([pinned], "ofullständig");
    }

    [Fact]
    public void AMicrosoftProductSignatureIsNotAWindowsComponent()
    {
        var chain = MicrosoftProduct;
        Assert.Equal(CatalogSignature.MicrosoftRoots[1], chain[^1].GetCertHashString(HashAlgorithmName.SHA256));
        Rejected(chain, "Windows-komponent");
    }

    [Fact]
    public void AWindowsComponentUsageUnderAnotherRootIsRejected()
    {
        using var rootKey = ECDsa.Create(ECCurve.NamedCurves.nistP256);
        var rootRequest = new CertificateRequest("CN=Microsoft Root Certificate Authority 2010, O=Microsoft Corporation", rootKey, HashAlgorithmName.SHA256);
        rootRequest.CertificateExtensions.Add(new X509BasicConstraintsExtension(true, false, 0, true));
        using var root = rootRequest.CreateSelfSigned(DateTimeOffset.UtcNow.AddDays(-1), DateTimeOffset.UtcNow.AddYears(5));
        using var leafKey = ECDsa.Create(ECCurve.NamedCurves.nistP256);
        var leafRequest = new CertificateRequest("CN=Microsoft Windows, O=Microsoft Corporation", leafKey, HashAlgorithmName.SHA256);
        leafRequest.CertificateExtensions.Add(new X509EnhancedKeyUsageExtension(
            new OidCollection { new(SignerIdentity.CodeSigning), new(CatalogSignature.WindowsComponent) }, false));
        using var leaf = leafRequest.Create(root.SubjectName, X509SignatureGenerator.CreateForECDsa(rootKey),
            DateTimeOffset.UtcNow.AddDays(-1), DateTimeOffset.UtcNow.AddYears(1), RandomNumberGenerator.GetBytes(12));
        Rejected([leaf, root], "Microsofts rotutfärdare");
    }

    [Fact]
    public void AnotherPublishersChainOrABrokenChainIsRejected()
    {
        var svep = new X509Certificate2Collection();
        svep.ImportFromPemFile(Path.Combine(AppContext.BaseDirectory, "Fixtures", "artifact-signing-chains.pem"));
        var leaf = svep.First(c => c.Subject.Contains("Svep", StringComparison.Ordinal));
        var intermediate = svep.First(c => c.SubjectName.RawData.AsSpan().SequenceEqual(leaf.IssuerName.RawData));
        var root = svep.First(c => c.SubjectName.RawData.AsSpan().SequenceEqual(intermediate.IssuerName.RawData));
        Rejected([leaf, intermediate, root], "Microsofts rotutfärdare");

        var windows = Windows2023;
        Rejected([windows[0], windows[2]], "bruten");
        Rejected([], "saknar utgivarcertifikat");
        Assert.Throws<InvalidDataException>(() => CatalogSignature.CheckSigner(windows, "not a pin", DirectML));
    }
}
