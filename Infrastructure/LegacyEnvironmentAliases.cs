namespace Vyracare.Api.Proceedings.Infrastructure;

/// <summary>Maps legacy deployment variables to ASP.NET configuration keys.</summary>
public static class LegacyEnvironmentAliases
{
    public static Dictionary<string, string?> Read(IEnumerable<KeyValuePair<string, string?>> environment)
    {
        var values = environment.ToLookup(item => item.Key, item => item.Value, StringComparer.OrdinalIgnoreCase);
        var result = new Dictionary<string, string?>();
        var mappings = new (string Legacy, string Nested, string ConfigurationKey)[]
        {
            ("MONGO_URI", "Mongo__ConnectionString", "Mongo:ConnectionString"),
            ("JWT_KEY", "Jwt__Key", "Jwt:Key"),
            ("JWT_ISSUER", "Jwt__Issuer", "Jwt:Issuer"),
            ("JWT_AUDIENCE", "Jwt__Audience", "Jwt:Audience"),
            ("CORS_ALLOWED_ORIGINS", "Cors__AllowedOrigins", "Cors:AllowedOrigins")
        };

        foreach (var (legacy, nested, key) in mappings)
        {
            var legacyValues = values[legacy].Where(value => !string.IsNullOrWhiteSpace(value)).Distinct().ToArray();
            var nestedValues = values[nested].Where(value => !string.IsNullOrWhiteSpace(value)).Distinct().ToArray();
            if (legacyValues.Length > 1 || nestedValues.Length > 1)
            {
                throw new InvalidOperationException($"Ambiguous environment variables for {key}.");
            }

            if (legacyValues.Length == 1 && nestedValues.Length == 0)
            {
                result[key] = legacyValues[0];
            }
        }

        return result;
    }
}
