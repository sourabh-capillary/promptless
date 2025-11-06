---
title: Get Customer Interactions
excerpt: >-
  Lets you to fetch store interactions with a specific customer. This includes
  SMSs, emails, sent to the customer; missed calls received from the customer’s
  registered mobile number; and surveys submitted by the customer.
api:
  file: customer-v11.json
  operationId: get-customer-interactions
deprecated: false
hidden: false
metadata:
  title: ''
  description: ''
  robots: index
next:
  description: ''
---
> 📘 Notes
>
> 1. Any one of the customer identifiers is required.
> 2. You can enable the OTP masking configuration and mask the OTPs. Refer to [documentation on OTP masking](https://docs.capillarytech.com/docs/setup-otp-verification-rules#masking-otps).

## Example request

```json Sample request Get customer interactions
curl --location 'https://eu.api.capillarytech.com/v1.1/customer/interaction?email=gcr9986%40gmail.com&format=json' \
--header 'Authorization: Basic ' \
--header 'Cookie: _cfuvid=NutM5aze4yrcjIjIzbpgbACLy6KicfQ2BllSUwfl6aY-1738925088455-0.0.1.1-604800000; _cfuvid=a0NmZQvi.30LKK7NvCQJgMpK8Ig15sul9um2ZFRucDk-1757422794990-0.0.1.1-604800000'
```

## Prerequisites

Make sure you have the right authentication and appropriate access control configured.

* **Access group resource:** Write access to customer group resource. For more information on access control, see the [access group documentation](https://docs.capillarytech.com/docs/access-group).
* **Authentication:** Basic authentication details. For more information on authentication, see the [Authentication documentation](https://docs.capillarytech.com/docs/api-client).

## Rate limit

* **Demo and Testing Clusters:** 1,000 requests per minute per API key
* **Other Organizations:** The rate limit is brand-specific.

To modify the limit, create a ticket with the Capillary Product support team.

## Query parameters

<Table align={["left","left","left","left"]}>
  <thead>
    <tr>
      <th>
        Field
      </th>

      <th>
        Type
      </th>

      <th>
        Required
      </th>

      <th>
        Description
      </th>
    </tr>
  </thead>

  <tbody>
    <tr>
      <td>
        identifierName
      </td>

      <td>
        enum
      </td>

      <td>
        Yes
      </td>

      <td>
        Type of customer identifier. Accepted values are: `email`, `mobile`, `external_id`, `card_number`, and `card_external_id`. At least one customer identifier is required.
      </td>
    </tr>

    <tr>
      <td>
        identifierValue
      </td>

      <td>
        string
      </td>

      <td>
        Yes
      </td>

      <td>
        Value for the identifier value.
      </td>
    </tr>

    <tr>
      <td>
        network
      </td>

      <td>
        enum
      </td>

      <td>
        Optional
      </td>

      <td>
        Filter results by communication network. Accepted values are `facebook`, `twitter`, `foursquare`, and `capillary`. Default network is Capillary.
      </td>
    </tr>

    <tr>
      <td>
        type
      </td>

      <td>
        enum
      </td>

      <td>
        Optional
      </td>

      <td>
        Filter results by interaction type. The types of interaction are:

        * `email` : for transaction email
        * `emailbulk` : for bulk email
        * `checkin ` : applicable only for foursquare/facebook
        * `like`, `comment` - for facebook
        * `mention` , `retweet`, `tweet` - only for Twitter network
        * `feedback` : only for Capillary)
        * `whatsapp`
        * `zalo`
        * `line`
        * `viber`
      </td>
    </tr>

    <tr>
      <td>
        limit
      </td>

      <td>
        integer
      </td>

      <td>
        Optional
      </td>

      <td>
        Maximum number of records to return per page. Default limit - 50.
      </td>
    </tr>

    <tr>
      <td>
        offset
      </td>

      <td>
        integer
      </td>

      <td>
        Optional
      </td>

      <td>
        Number of records to skip before starting to return results (zero-based). Default value - 0
      </td>
    </tr>

    <tr>
      <td>
        card_details
      </td>

      <td>

      </td>

      <td>
        Optional
      </td>

      <td>
        Default false
      </td>
    </tr>

    <tr>
      <td>
        user_id
      </td>

      <td>

      </td>

      <td>
        Optional
      </td>

      <td>
        Default false
      </td>
    </tr>

    <tr>
      <td>
        included_all_user_group2
      </td>

      <td>

      </td>

      <td>
        Optional
      </td>

      <td>
        Default false
      </td>
    </tr>

    <tr>
      <td>
        included_user_group2_loyalty_details
      </td>

      <td>

      </td>

      <td>
        Optional
      </td>

      <td>
        Default false
      </td>
    </tr>

    <tr>
      <td>
        fetch_type
      </td>

      <td>

      </td>

      <td>
        Optional
      </td>

      <td>
        Default ORG
      </td>
    </tr>

    <tr>
      <td>
        delayed_accrual
      </td>

      <td>

      </td>

      <td>
        Optional
      </td>

      <td>
        Default false
      </td>
    </tr>

    <tr>
      <td>
        ou_code
      </td>

      <td>

      </td>

      <td>
        Optional
      </td>

      <td>

      </td>
    </tr>

    <tr>
      <td>
        use_default_user_group2
      </td>

      <td>

      </td>

      <td>
        Optional
      </td>

      <td>

      </td>
    </tr>

    <tr>
      <td>
        user_group2_external_id, user_group2_id, user_group2_primary_user_id, user_group2_primary_user_identifier_type, user_group2_primary_user_identifier_value, user_group2_primary_user_source, user_group2_primary_user_accountId
      </td>

      <td>

      </td>

      <td>
        Optional
      </td>

      <td>

      </td>
    </tr>
  </tbody>
</Table>

## Example response

```json Sample response Get customer interactions
{
    "response": {
        "status": {
            "success": "true",
            "code": 200,
            "message": "Success"
        },
        "customer": {
            "id": "565118794",
            "mobile": "919353491050",
            "email": "gcr9986@gmail.com",
            "external_id": "",
            "interactions": {
                "network": [
                    {
                        "name": "capillary",
                        "interaction": [
                            {
                                "last_interaction_time": "null",
                                "used_status": false,
                                "count": 0,
                                "type": "survey"
                            },
                            {
                                "last_interaction_time": "null",
                                "used_status": false,
                                "count": 0,
                                "type": "whatsapp"
                            },
                            {
                                "last_interaction_time": "null",
                                "used_status": false,
                                "count": 0,
                                "type": "line"
                            },
                            {
                                "last_interaction_time": "null",
                                "used_status": false,
                                "count": 0,
                                "type": "zalo"
                            },
                            {
                                "last_interaction_time": "null",
                                "used_status": false,
                                "count": 0,
                                "type": "phone"
                            },
                            {
                                "last_interaction_time": "null",
                                "used_status": false,
                                "count": 0,
                                "type": "missed_call"
                            },
                            {
                                "last_interaction_time": "null",
                                "used_status": false,
                                "count": 0,
                                "type": "email"
                            },
                            {
                                "last_interaction_time": "null",
                                "used_status": false,
                                "count": 0,
                                "type": "sms"
                            }
                        ]
                    }
                ]
            },
            "item_status": {
                "success": "true",
                "code": 1000,
                "message": "Customer successfully retrieved"
            }
        }
    }
}
```

## Response parameters

| Field                       | Type    | Description                                                                                   |
| :-------------------------- | :------ | :-------------------------------------------------------------------------------------------- |
| .response                   | Object  | Indicates the response of the operation.                                                      |
| ..status                    | Object  | Indicates the status of the operation.                                                        |
| ...success                  | string  | Indicates the success of the operation.                                                       |
| ...code                     | integer | Code representing the status of the operation.                                                |
| ...message                  | string  | Message describing the status of the operation.                                               |
| ..customer                  | Array   | An array of customer objects.                                                                 |
| ...id                       | integer | Customer identifier.                                                                          |
| ...mobile                   | string  | Customer’s mobile number.                                                                     |
| ...email                    | string  | Customer’s valid email address.                                                               |
| ...external_id              | string  | Customer’s external identifier.                                                               |
| ...interactions             | Object  | Object containing the details of the interactions.                                            |
| ....network                 | Array   | Array of the network details.                                                                 |
| .....name                   | string  | Name of the customer.                                                                         |
| .....interaction            | Array   | An array containing interaction details.                                                      |
| ......last_interaction_time | string  | The date and time when the last interaction message was sent (format: "DD-MM-YYYY HH:mm:ss"). |
| ......used_status           | enum    | The status of the message (e.g., "TRUE, or FALSE").                                           |
| ......count                 | number  | The count of interactions.                                                                    |
| ......type                  | string  | The name of the interaction (e.g., "email").                                                  |

## Error codes

| Code | Description                                                                   |
| :--- | :---------------------------------------------------------------------------- |
| 500  | All requests have failed due to errors. Invalid or unsupported inputs passed. |

<br />