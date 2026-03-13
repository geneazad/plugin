# CI/CD Pipeline for DPH Deployment

This document outlines the CI/CD pipeline tasks required to validate and deploy the data product to IBM Data Product Hub (DPH).

## Pipeline Overview
The CI/CD pipeline automates the following tasks:
1. Validate the contract file.
2. Test the semantic query.
3. Publish the data product to DPH.

## Step 1: Validate Contract
- **Purpose**: Ensure the contract file adheres to the required schema and policies.
- **Validation Tasks**:
  - Check YAML syntax.
  - Validate required fields (e.g., `metric`, `owner`, `policy`).
  - Verify policy compliance (e.g., `internal_only`).
- **Tools**: Use a YAML linter and custom validation scripts.

## Step 2: Test Semantic Query
- **Purpose**: Verify that the semantic query in the contract file is functional and returns the expected results.
- **Validation Tasks**:
  - Execute the SQL query defined in the contract.
  - Compare results against test data.
  - Ensure query performance meets standards.
- **Tools**: Use a SQL testing framework (e.g., dbt, pytest-sql).

## Step 3: Publish to DPH
- **Purpose**: Deploy the validated data product to IBM Data Product Hub.
- **Deployment Tasks**:
  - Register the data product in DPH.
  - Verify successful registration.
  - Ensure the API endpoint is exposed.
- **Tools**: Use DPH CLI or API for deployment.

## Example GitHub Actions Workflow
Below is an example of a GitHub Actions workflow for the CI/CD pipeline:

```yaml
name: Deploy Data Product

on:
  push:
    branches:
      - main

jobs:
  validate-contract:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout code
        uses: actions/checkout@v3

      - name: Validate contract
        run: |
          yamllint contracts/invoice_collection_risk_14d.yaml
          python scripts/validate_contract.py contracts/invoice_collection_risk_14d.yaml

  test-semantic-query:
    runs-on: ubuntu-latest
    needs: validate-contract
    steps:
      - name: Checkout code
        uses: actions/checkout@v3

      - name: Test semantic query
        run: |
          pytest tests/test_semantic_query.py

  publish-to-dph:
    runs-on: ubuntu-latest
    needs: test-semantic-query
    steps:
      - name: Checkout code
        uses: actions/checkout@v3

      - name: Publish to DPH
        run: |
          python scripts/publish_to_dph.py contracts/invoice_collection_risk_14d.yaml
```

## Outcome
- The pipeline ensures that only validated and tested data products are deployed to DPH.
- Automates the deployment process, reducing manual effort and errors.