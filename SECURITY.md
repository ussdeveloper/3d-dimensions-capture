# Security Policy

## Supported Versions

| Version | Supported          |
| ------- | ------------------ |
| 1.0.x   | :white_check_mark: |

## Reporting a Vulnerability

If you discover a security vulnerability in 3D Dimensions Capture, please report it by creating a GitHub issue with the "security" label.

### What to Include

- Description of the vulnerability
- Steps to reproduce the issue
- Potential impact assessment
- Suggested fix (if known)

### Response Time

- **Acknowledgment**: Within 48 hours
- **Initial Assessment**: Within 1 week
- **Fix Timeline**: Varies by severity

### Security Considerations

This application:
- Processes local image files (no network access)
- Saves calibration data locally (calibration.json)
- Exports STL files to user-selected locations
- Does not collect or transmit user data

### Safe Usage Guidelines

1. **File Sources**: Only load trusted image files
2. **Export Locations**: Verify STL export paths
3. **Dependencies**: Keep requirements.txt packages updated
4. **Virtual Environment**: Use isolated Python environment

### Known Security Notes

- OpenCV image processing: Handles standard image formats safely
- STL export: Generates geometric data only
- No network communication or data collection
- All processing happens locally

## Contact

For security-related questions: Create a GitHub issue with security label.