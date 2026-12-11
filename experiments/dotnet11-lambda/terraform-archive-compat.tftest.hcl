mock_provider "aws" {}

variables {
  api_gateway_name             = "synthetic-api"
  lambda_function_name         = "synthetic-function"
  lambda_handler               = "Vyracare.Api.Proceedings"
  route_base_path              = "api/synthetic"
  lambda_runtime_mode          = "dotnet11-custom-al2023"
  lambda_environment_variables = { DOTNET_SYSTEM_GLOBALIZATION_APPLOCALICU = "67" }
}

run "archive_real_synthetic_package" {
  command = plan
  assert {
    condition     = aws_lambda_function.backend_api.runtime == "provided.al2023" && data.archive_file.lambda.output_base64sha256 != ""
    error_message = "Expected custom runtime and an archive with a computed hash."
  }
}
