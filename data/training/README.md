# Customer Response Training Dataset

## Overview

This dataset contains 10 synthetic customer response
examples for the Shramii Voice AI Agent.

It demonstrates multilingual natural-language
understanding and structured information extraction
for appliance repair appointment management.

## Dataset Format

- Format: JSON Lines (JSONL)
- Encoding: UTF-8
- Total examples: 10
- English examples: 4
- Hindi examples: 3
- Hinglish examples: 3

Each record contains:

- input: Natural-language customer response.
- output: Expected structured JSON extraction.

## Covered Scenarios

- Appointment confirmation
- Appointment cancellation
- Appointment rescheduling
- Appliance problem extraction
- Landmark extraction
- Preferred time normalization
- Ambiguous customer responses
- Urgent safety detection
- FAQ question extraction
- Customer opt-out

## Intended Usage

The dataset can be used for:

- Supervised fine-tuning
- Structured extraction evaluation
- Prompt engineering
- Multilingual regression testing
- Intent classification evaluation

## Privacy

All examples are synthetic. No real customer
information or personal records are included.

## Limitations

This is a small demonstration dataset prepared
for the internship assignment.

It is not sufficient for production-grade model
fine-tuning or comprehensive model evaluation.

No actual model fine-tuning has been performed.