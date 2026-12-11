mock_provider "aws" {}
mock_provider "archive" {}

variables {
  api_gateway_name             = "synthetic-api"
  lambda_function_name         = "synthetic-function"
  lambda_handler               = "Vyracare.Api.Proceedings"
  route_base_path              = "api/synthetic"
  lambda_runtime_mode          = "dotnet11-custom-al2023"
  lambda_environment_variables = { DOTNET_SYSTEM_GLOBALIZATION_APPLOCALICU = "67" }
}

run "pilot_package_matches_runtime_guards" {
  command = plan
  assert {
    condition     = aws_lambda_function.backend_api.runtime == "provided.al2023"
    error_message = "Expected the custom runtime."
  }
}

run "reject_missing_application_assembly" {
  command = plan
  variables {
    lambda_handler = "MissingSyntheticAssembly"
  }
  expect_failures = [aws_lambda_function.backend_api]
}
