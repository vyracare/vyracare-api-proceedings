using Vyracare.Api.Proceedings.Infrastructure;

namespace Vyracare.Api.Proceedings.Tests.Proceedings;

public class LegacyEnvironmentAliasesTests
{
    [Fact]
    public void MapsLegacyEnvironmentValuesToConfigurationKeys()
    {
        var values = new Dictionary<string, string?>
        {
            ["MONGO_URI"] = "mongodb://synthetic",
            ["JWT_KEY"] = "synthetic-key",
            ["JWT_ISSUER"] = "synthetic-issuer",
            ["JWT_AUDIENCE"] = "synthetic-audience",
            ["CORS_ALLOWED_ORIGINS"] = "https://example.invalid"
        };

        var result = LegacyEnvironmentAliases.Read(values);

        Assert.Equal("mongodb://synthetic", result["Mongo:ConnectionString"]);
        Assert.Equal("synthetic-key", result["Jwt:Key"]);
        Assert.Equal("synthetic-issuer", result["Jwt:Issuer"]);
        Assert.Equal("synthetic-audience", result["Jwt:Audience"]);
        Assert.Equal("https://example.invalid", result["Cors:AllowedOrigins"]);
    }

    [Fact]
    public void ExplicitNestedEnvironmentValuesTakePrecedence()
    {
        var values = new Dictionary<string, string?>
        {
            ["JWT_ISSUER"] = "legacy",
            ["JWT__ISSUER"] = "explicit"
        };

        var result = LegacyEnvironmentAliases.Read(values);

        Assert.DoesNotContain("Jwt:Issuer", result.Keys);
    }

    [Fact]
    public void IgnoresMissingAndWhitespaceValues()
    {
        var result = LegacyEnvironmentAliases.Read(new Dictionary<string, string?> { ["JWT_KEY"] = "  " });

        Assert.Empty(result);
    }

    [Fact]
    public void RejectsAmbiguousCaseVariants()
    {
        var values = new Dictionary<string, string?> { ["JWT_KEY"] = "first", ["jwt_key"] = "second" };

        Assert.Throws<InvalidOperationException>(() => LegacyEnvironmentAliases.Read(values));
    }
}
